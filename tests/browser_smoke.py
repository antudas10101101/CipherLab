"""Optional end-to-end checks using an isolated server and temporary notebook."""

import os
import socket
import subprocess
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path
from urllib.request import urlopen

from playwright.sync_api import expect, sync_playwright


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
    page.set_default_timeout(6000)
    page_errors = []
    page.on("pageerror", lambda e: page_errors.append(str(e)))
    page.on("dialog", lambda d: d.accept())
    page.goto(url)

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
        with page.expect_download() as waiting:
            click(name)
        waiting.value.save_as(target)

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
    pwd(True)
    click("Encrypt message")
    click("Use result as input")
    pwd()
    click("Decrypt message")
    expect(page.locator(".result")).to_have_text("Local secret ✓")
    click("RSA-OAEP")
    click("Generate key pair")
    expect(page.get_by_text("Private key loaded", exact=True)).to_be_visible()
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
    pwd()
    download("Decrypt file", tmp / "roundtrip.bin")
    assert (tmp / "roundtrip.bin").read_bytes() == original
    go("Secure notes")
    page.locator("textarea").fill("Read only with passphrase")
    pwd(True)
    click("Save and lock")
    expect(page.get_by_text("saved and locked.", exact=False)).to_be_visible()
    page.reload()
    page.locator(".notes button").first.click()
    page.get_by_placeholder("Note passphrase").fill("local test phrase 77")
    click("Unlock note")
    expect(page.locator("textarea")).to_have_value("Read only with passphrase")
    click("Lock note")
    page.get_by_placeholder("Note passphrase").fill("local test phrase 77")
    click("Delete with passphrase")
    expect(page.get_by_text("Note removed.")).to_be_visible()
    go("Password generator")
    expect(page.locator(".password")).not_to_have_text("Generate with new settings")
    assert len(page.locator(".password").inner_text()) == 24
    print("Files, notes, and password generator OK")
    go("Secure channel")
    click("Encrypt and send")
    click("Deliver to Bob")
    expect(page.get_by_text("Bob received", exact=False)).to_be_visible()
    page.locator("input[type=checkbox]").check()
    click("Deliver to Bob")
    expect(page.get_by_text("Authentication failed", exact=False)).to_be_visible()
    go("Challenges")
    click("C")
    click("Check answer")
    expect(page.get_by_text("1 of 6 challenges solved")).to_be_visible()
    page.reload()
    expect(page.get_by_text("1 of 6 challenges solved")).to_be_visible()
    go("Benchmarks")
    click("Run benchmark")
    expect(page.locator(".timing")).to_have_count(4)
    print("Transport, challenge progress and benchmarks OK")
    click("Use dark mode")
    click("CLI reference")
    expect(page.locator("dialog code").first).to_be_visible()
    page.keyboard.press("Escape")
    page.keyboard.press("Control+k")
    page.get_by_role("searchbox").fill("caesar")
    page.keyboard.press("Enter")
    expect(page.locator(".answer")).to_have_text("KHOOR ZRUOG")
    for width in [320, 390, 768, 1024, 1440]:
        page.set_viewport_size({"width": width, "height": 800})
        for name in [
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
        ]:
            page.goto(url + "#" + name)
            page.wait_for_timeout(80)
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), (
                width,
                name,
            )
    page.set_viewport_size({"width": 390, "height": 844})
    click("Open menu")
    go("Classical ciphers")
    expect(page.locator(".answer")).to_have_text("KHOOR ZRUOG")
    assert not page_errors, page_errors
    print("Search, dark mode and 50 viewport checks OK")


if __name__ == "__main__":
    with sync_playwright() as pl, tempfile.TemporaryDirectory() as d:
        browser = pl.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH"))
        try:
            with temporary_server(Path(d)) as url:
                exercise(browser.new_page(), Path(d), url)
        finally:
            browser.close()
