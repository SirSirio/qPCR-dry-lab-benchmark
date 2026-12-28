"""The owner's gel loading protocol for the Opentrons OT-2, in PyLabRobot 1.0. Begin with load_gel.py; NOTES.md says how one starts it."""

from .choices import Choices
from .load_gel import main
from .setup_check import NotReady

__all__ = ["Choices", "NotReady", "main"]
