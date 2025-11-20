"""
app.__main__

Entry point for CLI commands: python -m app <command>

Available commands:
    migration-status    Show custom breaks migration status
"""

import sys
import argparse


def main():
    """Main CLI entry point."""
    parser = argparse.ArgumentParser(
        description="Zelo API - Administrative CLI",
        prog="python -m app"
    )

    parser.add_argument(
        "command",
        choices=["migration-status"],
        help="Command to execute"
    )

    parser.add_argument(
        "--json",
        action="store_true",
        help="Output in JSON format"
    )

    parser.add_argument(
        "--detailed",
        action="store_true",
        help="Show detailed report"
    )

    args = parser.parse_args()

    # Route to appropriate command
    if args.command == "migration-status":
        from app.cli.migration_commands import migration_status_command
        migration_status_command(json_output=args.json, detailed=args.detailed)
    else:
        print(f"Unknown command: {args.command}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
