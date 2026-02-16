"""Entry point for AI Test Case Generation System."""

import sys
import streamlit.web.cli as stcli
from pathlib import Path


def main() -> None:
    """Launch Streamlit UI."""
    ui_path = Path(__file__).parent / "frontend" / "streamlit_ui.py"
    sys.argv = ["streamlit", "run", str(ui_path)]
    sys.exit(stcli.main())


if __name__ == "__main__":
    main()
