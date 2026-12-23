"""Optional end-to-end checks using an isolated server and temporary notebook."""

import hashlib
import os
import socket
import subprocess
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path
from urllib.request import urlopen

from playwright.sync_api import expect, sync_playwright

PAGES = (
    "classical",
    "modern",
    "hash",
    "signatures",
    "files",
    "notes",
    "passwords",
    "channel",
    "challenges",
    "benchmark",
)


@contextmanager
def temporary_server(tmp):
    root = Path(__file__).resolve().parents[1]
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    url = f"http://127.0.0.1:{port}/"
    env = dict(os.environ, CIPHERLAB_HOME=str(tmp / "notes"))
    proc = subprocess.Popen(
        ["bash", str(root / "cipherlab.sh"), "serve", "--no-browser", "--port", str(port)],
        cwd=root,
        env=env,
    )
    try:
        for _ in range(300):
            if proc.poll() is not None:
                raise RuntimeError("CipherLab server did not start")
            try:
                with urlopen(url + "api/status", timeout=0.5) as response:
                    if response.status == 200:
                        break
            except OSError:
                time.sleep(0.1)
        else:
            raise TimeoutError("Timed out waiting for CipherLab")
        yield url
    finally:
        proc.terminate()
        proc.wait(timeout=10)


def exercise(page, tmp, url):
    page.set_default_navigation_timeout(60000)
    page.set_default_timeout(30000)
    expect.set_options(timeout=30000)
    page_errors = []
    page.on("pageerror", lambda e: page_errors.append(str(e)))
    # Inspect origins inside the page. A Playwright request listener also serializes
    # entire uploads into the test runner and delays large-file download events.
    page.add_init_script("""
        performance.setResourceTimingBufferSize(1500)
        window.cspErrors = []
        document.addEventListener("securitypolicyviolation", e => window.cspErrors.push(e.violatedDirective))
    """)
    page.on("dialog", lambda d: d.accept())
    page.goto(url)

    def check_document():
        assert page.url.startswith(url), "Unexpected navigation away from the test server"
        assert not page.evaluate("window.cspErrors")
        external = page.evaluate("""() => performance.getEntriesByType('resource')
            .map(entry => new URL(entry.name))
            .filter(u => ['http:', 'https:'].includes(u.protocol) && u.origin !== location.origin)
            .map(u => u.origin)""")
        assert not external, external

    def btn(name):
        return page.get_by_role("button", name=name, exact=True)

    def click(name):
        btn(name).click()

    def go(name):
        page.get_by_role("link", name=name, exact=True).click()
        expect(page.locator("h1")).to_have_text(name)

    def pwd(repeat=False):
        page.get_by_placeholder("At least 12 characters" if repeat else "Original passphrase").fill(
            "local test phrase 77"
        )
        if repeat:
            page.get_by_placeholder("Repeat your passphrase").fill("local test phrase 77")

    def download(name, target):
        with page.expect_download(timeout=45000) as waiting:
            click(name)
        waiting.value.save_as(target)

    expect(page.locator(".answer")).to_have_text("KHOOR ZRUOG")
    page.locator("#source").fill("a" * 2001)
    expect(page.get_by_role("alert")).to_contain_text("character limit")
    expect(btn("Swap")).to_be_disabled()
    click("Clear input")
    expect(page.locator(".answer")).to_have_text("Waiting for input…")
    click("Reset example")
    expect(page.locator(".answer")).to_have_text("KHOOR ZRUOG")
    click("Increase key")
    expect(page.locator(".answer")).to_have_text("LIPPS ASVPH")
    click("Swap")
    expect(page.locator(".answer")).to_have_text("HELLO WORLD")
    click("Next step")
    expect(page.locator(".count")).to_contain_text("02")
    click("Play")
    expect(page.locator(".count")).to_contain_text("03")
    click("Pause")
    click("Expand visualization")
    expect(page.locator("dialog .wheel")).to_be_visible()
    page.keyboard.press("Escape")
    click("Reset example")
    for mode, cipher in [
        ("Vigenère", "SIXZB HSDZQ"),
        ("Playfair", "CFSUPMVNMTBZ"),
        ("Rail fence", "HOREL OLLWD"),
        ("Enigma", "ILBDA AMTAZ"),
    ]:
        click(mode)
        expect(page.locator(".answer")).to_have_text(cipher)
        click("Next step")
    print("Ciphers, playback and trace OK")
    go("Modern crypto")
    page.get_by_placeholder("Enter your message").fill("Local secret ✓")
    for field in ("At least 12 characters", "Repeat your passphrase"):
        page.get_by_placeholder(field).fill("a" * 1025)
    click("Encrypt message")
    expect(page.get_by_role("alert")).to_contain_text("1,024 UTF-8 bytes")
    pwd(True)
    page.get_by_placeholder("Repeat your passphrase").fill("a different phrase")
    click("Encrypt message")
    expect(page.get_by_role("alert")).to_contain_text("must match")
    pwd(True)
    btn("Show passphrase").first.click()
    expect(page.get_by_placeholder("At least 12 characters")).to_have_attribute("type", "text")
    click("Encrypt message")
    click("Use result as input")
    expect(page.get_by_placeholder("Original passphrase")).to_have_attribute("type", "password")
    page.get_by_placeholder("Original passphrase").fill("incorrect phrase")
    click("Decrypt message")
    expect(page.get_by_role("alert")).to_contain_text("Authentication failed")
    pwd()
    click("Decrypt message")
    expect(page.locator(".result")).to_have_text("Local secret ✓")
    click("RSA-OAEP")
    pem = page.locator("textarea.pem")
    pem.fill("-----BEGIN PRIVATE KEY-----")
    expect(pem).to_have_value("")
    expect(btn("Save public key")).to_be_disabled()
    pem.fill("wrong format")
    click("Save public key")
    expect(page.get_by_role("alert")).to_contain_text("valid RSA public key")
    click("Clear keys")
    click("Generate key pair")
    expect(page.get_by_text("Private key loaded", exact=True)).to_be_visible()
    expect(pem).not_to_be_editable()
    download("Save public key", tmp / "public.pem")
    assert (tmp / "public.pem").read_text() == pem.input_value()
    page.get_by_placeholder("Enter your message").fill("Short RSA test")
    click("Encrypt message")
    click("Use result as input")
    click("Decrypt message")
    expect(page.locator(".result")).to_have_text("Short RSA test")
    click("Save encrypted private key")
    pwd(True)
    download("Save protected copy", tmp / "key.clab")
    click("Clear keys")
    click("Load private key")
    page.locator("input[type=file]").set_input_files(tmp / "key.clab")
    page.get_by_placeholder("Key passphrase").fill("incorrect phrase")
    click("Load key pair")
    expect(page.locator("dialog").get_by_role("alert")).to_contain_text("Authentication failed")
    page.get_by_placeholder("Key passphrase").fill("local test phrase 77")
    click("Load key pair")
    expect(page.get_by_text("Private key loaded", exact=True)).to_be_visible()
    click("Decrypt message")
    expect(page.locator(".result")).to_have_text("Short RSA test")
    print("AES, RSA and protected key export/import OK")
    go("Hash functions")
    page.locator("textarea").fill("abc")
    click("Calculate hash")
    expect(page.locator(".result")).to_have_text(
        "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
    )
    page.get_by_placeholder("Paste hexadecimal digest").fill("0" * 64)
    click("Check integrity")
    expect(page.get_by_text("Checksum mismatch.")).to_be_visible()
    click("SHA-512")
    click("File")
    (tmp / "sample").write_bytes(b"abc\0\xff")
    page.locator("input[type=file]").set_input_files(tmp / "sample")
    expected = hashlib.sha512((tmp / "sample").read_bytes()).hexdigest()
    page.get_by_placeholder("Paste hexadecimal digest").fill(expected.upper())
    click("Check integrity")
    expect(page.locator(".result")).to_have_text(expected)
    expect(page.get_by_text("Checksums match.")).to_be_visible()
    go("Digital signatures")
    click("Generate key pair")
    expect(page.get_by_text("Private key loaded", exact=True)).to_be_visible()
    page.get_by_placeholder("Enter your message").fill("Original")
    click("Sign message")
    click("Try verification")
    click("Verify signature")
    expect(page.get_by_text("Signature verified.")).to_be_visible()
    page.get_by_placeholder("Enter your message").fill("Changed")
    click("Verify signature")
    expect(page.get_by_text("Signature is invalid", exact=False)).to_be_visible()
    print("Checksums and signatures OK")
    go("File encryption")
    original = bytes(range(256)) * 100
    (tmp / "raw.bin").write_bytes(original)
    page.locator("input[type=file]").set_input_files(tmp / "raw.bin")
    pwd(True)
    download("Encrypt file", tmp / "raw.bin.clab")
    click("Decrypt")
    page.locator("input[type=file]").set_input_files(tmp / "raw.bin.clab")
    page.get_by_placeholder("Original passphrase").fill("incorrect phrase")
    click("Decrypt file")
    expect(page.get_by_role("alert")).to_contain_text("Authentication failed")
    expect(btn("Download again")).to_have_count(0)
    pwd()
    download("Decrypt file", tmp / "roundtrip.bin")
    assert (tmp / "roundtrip.bin").read_bytes() == original
    damaged = bytearray((tmp / "raw.bin.clab").read_bytes())
    damaged[-1] ^= 1
    (tmp / "damaged.clab").write_bytes(damaged)
    page.locator("input[type=file]").set_input_files(tmp / "damaged.clab")
    pwd()
    click("Decrypt file")
    expect(page.get_by_role("alert")).to_contain_text("Authentication failed")
    expect(btn("Download again")).to_have_count(0)
    if os.environ.get("CHECK_LARGE_FILES") == "1":
        limit = 16 * 1024 * 1024
        raw = tmp / "max.bin"
        with raw.open("wb") as stream:
            stream.truncate(limit + 1)
        click("Encrypt")
        page.locator("input[type=file]").set_input_files(raw)
        pwd(True)
        click("Encrypt file")
        expect(page.get_by_role("alert")).to_contain_text("16 MiB")
        raw.write_bytes(bytes(range(256)) * (limit // 256))
        page.locator("input[type=file]").set_input_files(raw)
        pwd(True)
        download("Encrypt file", tmp / "max.clab")
        click("Decrypt")
        page.locator("input[type=file]").set_input_files(tmp / "max.clab")
        pwd()
        download("Decrypt file", tmp / "max.restored")
        assert raw.read_bytes() == (tmp / "max.restored").read_bytes()
        print("16 MiB file limit, rejection and byte comparison OK")
    go("Secure notes")
    page.locator("textarea").fill("Read only with passphrase")
    pwd(True)
    click("Save and lock")
    expect(page.get_by_text("saved and locked.", exact=False)).to_be_visible()
    check_document()
    storage = page.evaluate("JSON.stringify([localStorage,sessionStorage])")
    for secret in (
        "Read only with passphrase",
        "local test phrase 77",
        "PRIVATE KEY",
        "Local secret",
    ):
        assert secret not in storage
    page.reload()
    page.locator(".notes button").first.click()
    page.get_by_placeholder("Note passphrase").fill("incorrect phrase")
    click("Unlock note")
    expect(page.get_by_role("alert")).to_contain_text("Authentication failed")
    expect(page.locator("textarea")).to_have_count(0)
    page.get_by_placeholder("Note passphrase").fill("local test phrase 77")
    click("Unlock note")
    expect(page.locator("textarea")).to_have_value("Read only with passphrase")
    page.evaluate("window.dispatchEvent(new Event('pagehide'))")
    expect(page.locator("textarea")).to_have_count(0)
    expect(page.get_by_placeholder("Note passphrase")).to_have_value("")
    page.get_by_placeholder("Note passphrase").fill("local test phrase 77")
    click("Unlock note")
    click("Lock note")
    page.get_by_placeholder("Note passphrase").fill("local test phrase 77")
    click("Delete with passphrase")
    expect(page.get_by_text("Note removed.")).to_be_visible()
    go("Password generator")
    expect(page.locator(".password")).not_to_have_text("Generate with new settings")
    assert len(page.locator(".password").inner_text()) == 24
    page.locator("#length").press("End")
    click("Generate password")
    expect(page.locator(".password")).not_to_have_text("Generate with new settings")
    assert len(page.locator(".password").inner_text()) == 128
    click("Clear")
    expect(btn("Copy password")).to_be_disabled()
    print("Files, notes, and password generator OK")
    go("Secure channel")
    click("Encrypt and send")
    click("Deliver to Bob")
    expect(page.get_by_text("Bob received", exact=False)).to_be_visible()
    page.locator("input[type=checkbox]").check()
    click("Deliver to Bob")
    expect(page.get_by_text("Authentication failed", exact=False)).to_be_visible()
    go("Challenges")
    click("W")
    click("Check answer")
    expect(page.get_by_role("alert")).to_contain_text("Try again")
    click("C")
    click("Check answer")
    expect(page.get_by_text("1 of 6 challenges solved")).to_be_visible()
    check_document()
    page.reload()
    expect(page.get_by_text("1 of 6 challenges solved")).to_be_visible()
    for answer in [
        "A repeating keyword",
        "Compute and compare the SHA-256 digest",
        "Alice’s trusted public key",
        "Reject the message",
        "Its original passphrase",
    ]:
        click(answer)
        click("Check answer")
        if answer != "Its original passphrase":
            click("Next challenge")
    expect(page.locator(".badges .earned")).to_have_count(3)
    click("Start over")
    expect(page.locator(".badges .earned")).to_have_count(0)
    go("Benchmarks")
    for size in ("64", "1", "1024"):
        page.locator("select").select_option(size)
        click("Run benchmark")
        expect(page.locator(".timing")).to_have_count(4)
    print("Transport, challenge progress and benchmarks OK")
    click("Use dark mode")
    check_document()
    page.reload()
    expect(btn("Use light mode")).to_be_visible()
    click("CLI reference")
    expect(page.locator("dialog code").first).to_be_visible()
    page.keyboard.press("Escape")
    page.keyboard.press("Control+k")
    page.get_by_role("searchbox").fill("caesar")
    page.keyboard.press("Enter")
    expect(page.locator(".answer")).to_have_text("KHOOR ZRUOG")
    for width in [320, 390, 768, 1024, 1440]:
        page.set_viewport_size({"width": width, "height": 800})
        for name in PAGES:
            page.goto(url + "#" + name)
            expect(page.locator("a[aria-current=page]")).to_have_attribute("href", "#" + name)
            page.evaluate("document.fonts.ready")
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), (
                width,
                name,
            )
    page.set_viewport_size({"width": 390, "height": 844})
    click("Open menu")
    go("Classical ciphers")
    expect(page.locator(".answer")).to_have_text("KHOOR ZRUOG")
    check_document()
    assert not page_errors, page_errors
    print("Search, dark mode and 50 viewport checks OK")


def accessibility(page, url, axe_path):
    """Run the local axe-core script on both themes without loading a remote CDN."""
    page.add_init_script(path=axe_path)
    page.set_viewport_size({"width": 1366, "height": 820})
    page.goto(url)
    for theme in ("light", "dark"):
        button = page.get_by_role("button", name="Use " + theme + " mode")
        expect(page.locator("h1")).to_be_visible()
        if button.is_visible():
            button.click()
        expect(page.locator("html")).to_have_attribute("data-theme", theme)
        for name in PAGES:
            page.goto(url + "#" + name)
            expect(page.locator("a[aria-current=page]")).to_have_attribute("href", "#" + name)
            page.evaluate("document.fonts.ready")
            issues = page.evaluate("""async () => (await axe.run(document, {runOnly: {
                type: 'tag', values: ['wcag2a','wcag2aa','wcag21a','wcag21aa']
            }})).violations.map(v => [v.id,v.nodes.map(n => n.target)])""")
            assert not issues, (theme, name, issues)
    print("20 automated accessibility scans OK")


if __name__ == "__main__":
    with sync_playwright() as pl, tempfile.TemporaryDirectory() as d:
        engine = os.environ.get("BROWSER", "chromium")
        driver = {"chromium": pl.chromium, "webkit": pl.webkit, "firefox": pl.firefox}[engine]
        browser = driver.launch(executable_path=os.environ.get(engine.upper() + "_PATH"))
        print(engine, browser.version)
        try:
            with temporary_server(Path(d)) as url:
                exercise(browser.new_page(), Path(d), url)
                if os.environ.get("AXE_PATH"):
                    accessibility(browser.new_page(), url, os.environ["AXE_PATH"])
        finally:
            browser.close()
