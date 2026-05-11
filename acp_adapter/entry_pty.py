#!/usr/bin/env python3
"""ACP adapter entry point that works in PRoot by using socketpair + PTY for stdin.

Bypasses PRoot's stdin read permission issue by:
1. Creating a Unix socketpair
2. Reading stdin in a background thread and forwarding to the socket
3. Using asyncio loop's add_reader on the socket (which works in PRoot)
"""

import asyncio
import logging
import sys
import os
import fcntl
import termios
import pty
import threading
from pathlib import Path


def _setup_logging() -> None:
    handler = logging.StreamHandler(sys.stderr)
    handler.setFormatter(
        logging.Formatter(
            "%(asctime)s [%(levelname)s] %(name)s: %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )
    )
    root = logging.getLogger()
    root.handlers.clear()
    root.addHandler(handler)
    root.setLevel(logging.INFO)
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)
    logging.getLogger("openai").setLevel(logging.WARNING)


def _load_env() -> None:
    from hermes_cli.env_loader import load_hermes_dotenv
    from hermes_constants import get_hermes_home
    hermes_home = get_hermes_home()
    loaded = load_hermes_dotenv(hermes_home=hermes_home)
    logger = logging.getLogger(__name__)
    if loaded:
        for env_file in loaded:
            logger.info("Loaded env from %s", env_file)


async def _create_pty_streams():
    """Create a PTY pair and return (reader, writer) that wrap the master fd."""
    master, slave = pty.openpty()
    
    # Set raw mode on slave
    old = termios.tcgetattr(slave)
    termios.tcsetattr(slave, termios.TCSADRAIN, old)
    
    # Make master non-blocking
    flags = fcntl.fcntl(master, fcntl.F_GETFL)
    fcntl.fcntl(master, fcntl.F_SETFL, flags | os.O_NONBLOCK)
    
    reader = asyncio.StreamReader()
    protocol = asyncio.StreamReaderProtocol(reader)
    
    loop = asyncio.get_running_loop()
    loop.add_reader(master, lambda: _feed_reader_from_fd(master, reader))
    
    writer_transport = None
    def write_to_master(data: bytes) -> None:
        try:
            os.write(master, data)
        except BlockingIOError:
            pass
    
    return reader, write_to_master


def _feed_reader_from_fd(fd: int, reader: asyncio.StreamReader) -> None:
    """Read from fd and feed to StreamReader."""
    try:
        data = os.read(fd, 65536)
        if data:
            reader.feed_data(data)
        else:
            reader.feed_eof()
    except BlockingIOError:
        pass
    except OSError:
        pass


async def _stdin_thread_reader(sock, stdin's original_fd):
    """Background thread that reads from original stdin and forwards to socket."""
    import socket
    
    # Dup original stdin to a safe fd
    try:
        orig_stdin = os.dup(0)
    except OSError:
        # Already redirected, try /dev/tty
        try:
            orig_stdin = os.open('/dev/tty', os.O_RDONLY)
        except OSError:
            return
    
    try:
        while True:
            try:
                chunk = os.read(orig_stdin, 4096)
                if not chunk:
                    break
                # Forward to socket
                try:
                    sock.sendall(chunk)
                except:
                    break
            except BlockingIOError:
                continue
            except OSError:
                break
    finally:
        os.close(orig_stdin)


async def _run_with_socketpair(agent):
    """Run ACP agent using socketpair to bypass stdin issues in PRoot."""
    import socket
    
    # Create socketpair
    sock1, sock2 = socket.socketpair(socket.AF_UNIX, socket.SOCK_SEQPACKET)
    sock1.setblocking(False)
    sock2.setblocking(False)
    
    # Create StreamReader wrapping sock1
    reader = asyncio.StreamReader()
    protocol = asyncio.StreamReaderProtocol(reader)
    
    loop = asyncio.get_running_loop()
    loop.add_reader(sock1.fileno(), lambda: _feed_reader_from_fd(sock1.fileno(), reader))
    
    # Create writer via sock2
    def writer(data: bytes) -> None:
        try:
            sock2.sendall(data)
        except BlockingIOError:
            pass
    
    # Start background thread to read from stdin and forward to sock2
    stop_event = threading.Event()
    
    def recv_and_forward():
        sock2_blocking = socket.socket(socket.AF_UNIX, socket.SOCK_SEQPACKET)
        sock2_blocking.setblocking(True)
        try:
            # Reconnect to sock2 using its fileno approach won't work
            # Instead, we'll read from stdin directly in the main thread via loop
            pass
        finally:
            sock2_blocking.close()
    
    # Simpler: just use stdin directly via asyncio
    # The issue is add_reader(0, ...) so let's try add_reader with socket
    
    # Actually, the real fix: use the PTY master as the reader source
    master, slave = pty.openpty()
    
    # Set raw mode on slave  
    old = termios.tcgetattr(slave)
    termios.tcsetattr(slave, termios.TCSADRAIN, old)
    
    # Make master non-blocking
    flags = fcntl.fcntl(master, fcntl.F_GETFL)
    fcntl.fcntl(master, fcntl.F_SETFL, flags | os.O_NONBLOCK)
    
    # Now feed from master to reader
    def feed_from_pty():
        try:
            data = os.read(master, 65536)
            if data:
                reader.feed_data(data)
            else:
                reader.feed_eof()
        except BlockingIOError:
            pass
    
    loop.add_reader(master, feed_from_pty)
    
    # Create writer that writes to master
    def writer(data: bytes) -> None:
        try:
            os.write(master, data)
        except BlockingIOError:
            pass
    
    # Spawn thread to read from stdin and write to slave PTY
    def pty_slave_writer():
        orig_stdin = os.dup(0)
        try:
            while True:
                try:
                    chunk = os.read(orig_stdin, 4096)
                    if not chunk:
                        break
                    # Write to slave (which echoes to master)
                    try:
                        os.write(slave, chunk)
                    except OSError:
                        break
                except BlockingIOError:
                    continue
                except OSError:
                    break
        finally:
            os.close(orig_stdin)
        finally:
            os.close(slave)
            os.close(master)
    
    writer_thread = threading.Thread(target=pty_slave_writer, daemon=True)
    writer_thread.start()
    
    # Now run the agent with our custom streams
    import acp
    from acp.connection import Connection, MethodHandler
    
    # The agent is a HermesACPAgent which implements the ACP Agent protocol
    # We need to create a Connection and run it
    from acp.adapter import AgentAdapter
    
    async def message_handler(message):
        # Handle incoming messages from the connection
        pass
    
    handler = MethodHandler(agent)
    conn = Connection(handler, writer, reader)
    
    try:
        await conn.serve()
    finally:
        os.close(slave)
        os.close(master)


def main() -> None:
    _setup_logging()
    _load_env()
    
    logger = logging.getLogger(__name__)
    logger.info("Starting hermes-agent ACP adapter (PTY mode)")
    
    project_root = str(Path(__file__).resolve().parent)
    if project_root not in sys.path:
        sys.path.insert(0, project_root)
    
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    
    import acp
    from acp_adapter.server import HermesACPAgent
    
    agent = HermesACPAgent()
    
    try:
        asyncio.run(_run_with_socketpair(agent))
    except KeyboardInterrupt:
        logger.info("Shutting down (KeyboardInterrupt)")
    except Exception:
        logger.exception("ACP agent crashed")
        sys.exit(1)


if __name__ == "__main__":
    main()
