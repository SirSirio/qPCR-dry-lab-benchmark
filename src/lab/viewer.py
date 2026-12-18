"""Starting and stopping the 3D viewer. Kept apart so headless tests never bind a port."""

from pylabrobot.visualizer3D.server import Viewer3D


async def start_viewer(workcell, *, open_browser: bool = True) -> Viewer3D:
    """Serve the workcell's facility in the browser; wait for a page before anything moves."""
    viewer = Viewer3D(workcell.facility, name="PCR Agent Lab", open_browser=open_browser)
    await viewer.start()
    if open_browser:
        await viewer.wait_for_browser(timeout=60)
    return viewer


async def stop_viewer(viewer: Viewer3D) -> None:
    await viewer.stop()
