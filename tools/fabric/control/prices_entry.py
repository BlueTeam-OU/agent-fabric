"""The path bin/fabric-prices runs. As ctl_entry.py: run as a script, sys.path[0] is control/, whose secrets.py and tools.py would
shadow the standard library's and the fabric's own."""
import os
import sys

sys.path[0] = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))

from control import prices_refresh  # noqa: E402

sys.exit(prices_refresh.main(sys.argv[1:]))
