"""Allow running with `python -m iran_intel`."""

import asyncio

from iran_intel.orchestrator import main

if __name__ == "__main__":
    asyncio.run(main())
