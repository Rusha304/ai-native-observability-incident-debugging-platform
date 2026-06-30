"""Telemetry ingestor entry point."""

import asyncio

from workers.telemetry_ingestor.consumer import run_ingestor


def main():
    asyncio.run(run_ingestor())


if __name__ == "__main__":
    main()
