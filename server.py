"""Entrypoint for starting the CredVault full-stack server."""

from credvault_backend.config import Config, load_config
from credvault_backend.db import Database
from credvault_backend.repositories import CredVaultRepository
from credvault_backend.router import AppContext, CredVaultHTTPServer


def create_server(config: Config | None = None, quiet: bool = False) -> CredVaultHTTPServer:
    """Initialize SQLite database and construct a configured full-stack HTTP server."""
    cfg = config or load_config()
    db = Database(cfg.db_path)
    db.init_db(cfg)
    repo = CredVaultRepository(db)
    context = AppContext(config=cfg, repo=repo)
    return CredVaultHTTPServer((cfg.host, cfg.port), context=context, quiet=quiet)


def main() -> None:
    cfg = load_config()
    server = create_server(cfg)
    host, port = server.server_address
    print(f"CredVault full-stack server listening on http://{host}:{port}")
    print(f"Frontend root: {cfg.frontend_dir}")
    print(f"SQLite database: {cfg.db_path}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down CredVault server...")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
