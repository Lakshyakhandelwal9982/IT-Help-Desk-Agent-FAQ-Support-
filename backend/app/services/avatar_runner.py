"""
Headless Chromium runner that auto-launches Riya's avatar page and joins a
Teams meeting.

The avatar page itself does all the heavy lifting (WebRTC to Azure TTS Avatar,
ACS Teams interop, Azure Speech captions → agent bridge). This runner just
opens the page in a fully-automated Chromium with fake-media permissions so
there's no user interaction required.

One instance per concurrent call. The browser stays alive until the meeting
ends (call state Disconnected) or is explicitly stopped.
"""
import asyncio
import logging
import uuid
from dataclasses import dataclass, field
from typing import Optional
from urllib.parse import quote

logger = logging.getLogger(__name__)


@dataclass
class AvatarSession:
    session_id: str
    meeting_url: str
    page_url: str
    playwright: object = None
    browser: object = None
    page: object = None
    task: Optional[asyncio.Task] = None
    started_at: float = field(default_factory=lambda: asyncio.get_event_loop().time())


_sessions: dict[str, AvatarSession] = {}


async def launch_riya_in_meeting(meeting_url: str, avatar_page_base: str) -> AvatarSession:
    """Launch a headless Chromium that opens the avatar page with auto-join params.

    Returns once the browser process is up; the page drives itself from there.
    """
    from playwright.async_api import async_playwright

    session_id = "avatar-" + uuid.uuid4().hex[:12]
    page_url = (
        f"{avatar_page_base.rstrip('/')}/static/avatar.html"
        f"?auto=1&meeting={quote(meeting_url, safe='')}"
    )

    logger.info("Launching Riya session %s for meeting %s", session_id, meeting_url[:60])
    pw = await async_playwright().start()

    # Flags to allow microphone/camera without a prompt in headless Chromium,
    # and use fake media devices so WebRTC doesn't require real hardware.
    browser = await pw.chromium.launch(
        headless=True,
        args=[
            "--use-fake-ui-for-media-stream",
            "--use-fake-device-for-media-stream",
            "--autoplay-policy=no-user-gesture-required",
            "--allow-running-insecure-content",
            "--disable-web-security",  # avoid ICE/mixed-content blockers in dev
            "--no-sandbox",
        ],
    )
    context = await browser.new_context(
        permissions=["microphone", "camera"],
        ignore_https_errors=True,
    )
    page = await context.new_page()

    # Relay console messages into our backend logs for visibility
    page.on("console", lambda msg: logger.info("[riya/%s] console[%s]: %s",
                                               session_id, msg.type, msg.text[:300]))
    page.on("pageerror", lambda err: logger.error("[riya/%s] pageerror: %s", session_id, err))

    await page.goto(page_url, wait_until="domcontentloaded")
    logger.info("[riya/%s] page loaded, avatar will auto-start and auto-join", session_id)

    session = AvatarSession(
        session_id=session_id,
        meeting_url=meeting_url,
        page_url=page_url,
        playwright=pw,
        browser=browser,
        page=page,
    )
    _sessions[session_id] = session
    return session


async def stop_session(session_id: str) -> bool:
    sess = _sessions.pop(session_id, None)
    if not sess:
        return False
    try:
        if sess.page: await sess.page.close()
        if sess.browser: await sess.browser.close()
        if sess.playwright: await sess.playwright.stop()
    except Exception as e:
        logger.warning("Error stopping session %s: %s", session_id, e)
    logger.info("Stopped session %s", session_id)
    return True


async def stop_all():
    for sid in list(_sessions.keys()):
        await stop_session(sid)


def list_sessions() -> list[dict]:
    return [
        {
            "session_id": s.session_id,
            "meeting_url": s.meeting_url,
            "started_at": s.started_at,
        }
        for s in _sessions.values()
    ]
