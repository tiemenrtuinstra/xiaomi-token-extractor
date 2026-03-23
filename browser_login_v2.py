#!/usr/bin/env python3
"""
Xiaomi Token Extractor - Browser Login v2
Met correcte API signing.
"""

import json
import time
import hashlib
import random
import base64
import hmac
import requests

from playwright.sync_api import sync_playwright


class XiaomiTokenExtractor:
    def __init__(self):
        self.user_id = None
        self.service_token = None
        self.ssecurity = None

    def generate_nonce(self):
        millis = int(round(time.time() * 1000))
        nonce_bytes = random.randbytes(8) + (millis // 60000).to_bytes(4, 'big')
        return base64.b64encode(nonce_bytes).decode()

    def signed_nonce(self, nonce):
        hash_object = hashlib.sha256(
            base64.b64decode(self.ssecurity) + base64.b64decode(nonce)
        )
        return base64.b64encode(hash_object.digest()).decode()

    def generate_signature(self, path, signed_nonce, nonce, data):
        sign_string = f"{path}&{signed_nonce}&{nonce}&data={data}"
        signature = hmac.new(
            base64.b64decode(signed_nonce),
            sign_string.encode(),
            hashlib.sha256
        )
        return base64.b64encode(signature.digest()).decode()

    def get_devices(self, region="de"):
        if not self.service_token or not self.ssecurity:
            return []

        url = f"https://{'' if region == 'cn' else region + '.'}api.io.mi.com/app/home/device_list"
        data = '{"getVirtualModel":false,"getHuamiDevices":0}'

        nonce = self.generate_nonce()
        s_nonce = self.signed_nonce(nonce)
        signature = self.generate_signature("/home/device_list", s_nonce, nonce, data)

        headers = {
            "User-Agent": "Android-7.1.1-1.0.0-ONEPLUS A3010-136-ABCDEF APP/xiaomi.smarthome APPV/62830",
            "x-xiaomi-protocal-flag-cli": "PROTOCAL-HTTP2",
            "Content-Type": "application/x-www-form-urlencoded",
            "Cookie": f"userId={self.user_id};serviceToken={self.service_token}",
        }

        payload = {
            "signature": signature,
            "_nonce": nonce,
            "data": data
        }

        try:
            response = requests.post(url, headers=headers, data=payload, timeout=10)
            result = response.json()
            if result.get("code") == 0:
                return result.get("result", {}).get("list", [])
        except Exception as e:
            print(f"    Error: {e}")

        return []


def main():
    print("=" * 60)
    print("   Xiaomi Token Extractor v2 - Browser Login")
    print("=" * 60)
    print()
    print("Een browser venster wordt geopend.")
    print("Log in op je Xiaomi account.")
    print()

    extractor = XiaomiTokenExtractor()

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)
        context = browser.new_context()
        page = context.new_page()

        # First, get the login page to get qs and _sign
        print("[*] Stap 1: Login pagina laden...")
        page.goto("https://account.xiaomi.com/fe/service/login/password?sid=xiaomiio&_locale=en_US")
        page.set_viewport_size({"width": 1200, "height": 800})

        print("[*] Log nu in op je Xiaomi account in de browser...")
        print("[*] Wachten op login (max 10 minuten)...")

        # Wait for redirect after login
        max_wait = 600
        start_time = time.time()
        logged_in = False

        while time.time() - start_time < max_wait:
            current_url = page.url

            # Check if we got redirected to the callback with tokens
            if "sts.api.io.mi.com" in current_url or "callback" in current_url:
                print("[+] Login redirect gedetecteerd!")
                time.sleep(2)

                # Try to extract tokens from URL or cookies
                cookies = context.cookies()
                for cookie in cookies:
                    if cookie['name'] == 'serviceToken':
                        extractor.service_token = cookie['value']
                    if cookie['name'] == 'userId':
                        extractor.user_id = cookie['value']

                if extractor.service_token:
                    logged_in = True
                    break

            # Check cookies periodically
            cookies = context.cookies()
            for cookie in cookies:
                if cookie['name'] == 'serviceToken':
                    extractor.service_token = cookie['value']
                if cookie['name'] == 'userId':
                    extractor.user_id = cookie['value']

            if extractor.service_token and extractor.user_id:
                logged_in = True
                print("[+] Login cookies gedetecteerd!")
                break

            time.sleep(1)

        if not logged_in:
            print("[!] Login timeout")
            browser.close()
            return

        print(f"[+] User ID: {extractor.user_id}")

        # Now we need to get ssecurity - navigate to the API endpoint that returns it
        print("[*] Stap 2: Security token ophalen...")

        # Try to get ssecurity by making a direct call to the login endpoint
        # This might give us the security info we need
        try:
            ssec_url = "https://account.xiaomi.com/pass/serviceLogin?sid=xiaomiio&_json=true"
            page.goto(ssec_url)
            time.sleep(2)

            content = page.content()

            # Look for ssecurity in the response
            if "ssecurity" in content:
                import re
                match = re.search(r'"ssecurity"\s*:\s*"([^"]+)"', content)
                if match:
                    extractor.ssecurity = match.group(1)
                    print(f"[+] SSecurity gevonden!")
        except Exception as e:
            print(f"[!] Kon ssecurity niet ophalen: {e}")

        # If we still don't have ssecurity, try alternative method
        if not extractor.ssecurity:
            print("[*] Alternatieve methode voor ssecurity...")

            # Navigate to account page that might expose tokens
            page.goto("https://i.mi.com/")
            time.sleep(3)

            # Check local storage and cookies
            try:
                storage = page.evaluate("() => JSON.stringify(localStorage)")
                if "ssecurity" in storage.lower():
                    print("[+] SSecurity in localStorage gevonden")
            except:
                pass

        browser.close()

        # If we have ssecurity, try to get devices
        if extractor.ssecurity:
            print()
            print("[*] Ophalen apparaten...")

            regions = ["de", "cn", "us", "ru", "sg", "tw", "in", "i2"]
            all_devices = []

            for region in regions:
                print(f"[*] Scannen regio: {region}...")
                devices = extractor.get_devices(region)
                if devices:
                    print(f"[+] {len(devices)} apparaten gevonden in {region}")
                    for d in devices:
                        d['_region'] = region
                    all_devices.extend(devices)
                else:
                    print(f"[-] Geen apparaten in {region}")

            if all_devices:
                print("\n" + "=" * 60)
                print(f"GEVONDEN APPARATEN ({len(all_devices)})")
                print("=" * 60)

                for i, device in enumerate(all_devices, 1):
                    print(f"\n--- Apparaat {i} ---")
                    print(f"Naam:   {device.get('name', 'Onbekend')}")
                    print(f"Model:  {device.get('model', 'Onbekend')}")
                    print(f"IP:     {device.get('localip', 'N/A')}")
                    print(f"Token:  {device.get('token', 'N/A')}")
                    print(f"MAC:    {device.get('mac', 'N/A')}")

                # Export
                with open("xiaomi_devices.json", "w") as f:
                    json.dump(all_devices, f, indent=2)
                print(f"\n[+] Geexporteerd naar xiaomi_devices.json")
            else:
                print("\n[!] Geen apparaten gevonden")
        else:
            print()
            print("[!] Kon ssecurity niet ophalen.")
            print("[!] Alternatief: gebruik de Mi Home app methode")
            print()
            print("    Je hebt wel succesvol ingelogd! Hier zijn je gegevens:")
            print(f"    User ID: {extractor.user_id}")
            print(f"    Service Token: {extractor.service_token[:50]}...")
            print()
            print("    Probeer een van deze alternatieven:")
            print("    1. Xiaomi Home Token Getter Chrome extensie")
            print("    2. https://github.com/nicwigs/xiaomiTokenGetter")


if __name__ == "__main__":
    main()
