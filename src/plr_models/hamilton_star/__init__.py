"""The Hamilton STARlet in PyLabRobot's 3D viewer, better than plain boxes.

    from src.plr_models.hamilton_star import improve
    improve(star)                       # any time after the robot was made, before or after its setup
"""

from .improve import improve

__all__ = ["improve"]
