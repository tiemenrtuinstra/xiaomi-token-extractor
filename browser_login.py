#!/usr/bin/env python3
"""
Xiaomi Token Extractor - Browser Login Methode
Log handmatig in via de browser en haal automatisch tokens op.
"""

import json
import time
import hashlib
import random
import string
import base64
import hmac

from playwright.sync_api import sync_playwright


def generate_nonce():
    """Generate a nonce for API signing."""
    millis = int(round(time.time() * 1000))
    nonce_bytes = random.randbytes(8) + (millis // 60000).to_bytes(4, 'big')
    return base64.b64encode(nonce_bytes).decode()


def signed_nonce(ssecurity, nonce):
    """Generate signed nonce."""
    hash_object = hashlib.sha256(base64.b64decode(ssecurity) + base64.b64decode(nonce))
    return base64.b64encode(hash_object.digest()).decode()


def generate_signature(path, s_nonce, nonce, data):
    """Generate request signature."""
    sign_string = f"{path}&{s_nonce}&{nonce}&data={data}"
    signature = hmac.new(
        base64.b64decode(s_nonce),
        sign_string.encode(),
        hashlib.sha256
    )
    return base64.b64encode(signature.digest()).decode()


def get_devices_for_region(page, region, user_id, service_token, ssecurity):
    """Fetch devices for a specific region."""
    url = f"https://{'' if region == 'cn' else region + '.'}api.io.mi.com/app/home/device_list"

    data = '{"getVirtualModel":false,"getHuamiDevices":0}'
    nonce = generate_nonce()
    s_nonce = signed_nonce(ssecurity, nonce)
    signature = generate_signature("/home/device_list", s_nonce, nonce, data)

    # Use page.evaluate to make the request with cookies
    result = page.evaluate(f'''
        async () => {{
            const response = await fetch("{url}", {{
                method: "POST",
                headers: {{
                    "Content-Type": "application/x-www-form-urlencoded",
                    "x-xiaomi-protocal-flag-cli": "PROTOCAL-HTTP2"
                }},
                body: new URLSearchParams({{
                    "signature": "{signature}",
                    "_nonce": "{nonce}",
                    "data": '{data}'
                }})
            }});
            return await response.json();
        }}
    ''')

    if result and result.get("code") == 0:
        return result.get("result", {}).get("list", [])
    return []


def main():
    print("=" * 60)
    print("   Xiaomi Token Extractor - Browser Login")
    print("=" * 60)
    print()
    print("Een browser venster wordt geopend.")
    print("Log in op je Xiaomi account (inclusief 2FA indien nodig).")
    print("Na succesvolle login worden de tokens automatisch opgehaald.")
    print()

    with sync_playwright() as p:
        # Launch browser (visible)
        browser = p.chromium.launch(headless=False)
        context = browser.new_context()
        page = context.new_page()

        # Navigate to Xiaomi login - use the regular login page
        login_url = "https://account.xiaomi.com/fe/service/login/password?sid=xiaomiio&_locale=en_US"
        page.goto(login_url)

        # Maximize window for better visibility
        page.set_viewport_size({"width": 1200, "height": 800})

        print()
        print("[*] Browser geopend. Log nu in op je Xiaomi account.")
        print("[*] Wachten tot login is voltooid...")
        print()

        # Wait for successful login (check for serviceToken cookie)
        max_wait = 600  # 10 minutes
        start_time = time.time()
        logged_in = False

        while time.time() - start_time < max_wait:
            current_url = page.url
            cookies = context.cookies()
            service_token = None
            user_id = None

            for cookie in cookies:
                if cookie['name'] == 'serviceToken':
                    service_token = cookie['value']
                if cookie['name'] == 'userId':
                    user_id = cookie['value']
                if cookie['name'] == 'cUserId':
                    user_id = cookie['value']

            if service_token and user_id:
                logged_in = True
                print("[+] Login gedetecteerd!")
                break

            # Check various success indicators in URL
            success_indicators = ['sts.api.io.mi.com', 'home.mi.com', 'i.mi.com', 'callback', 'code=0']
            if any(ind in current_url for ind in success_indicators):
                time.sleep(3)
                cookies = context.cookies()
                for cookie in cookies:
                    if cookie['name'] == 'serviceToken':
                        service_token = cookie['value']
                    if cookie['name'] == 'userId' or cookie['name'] == 'cUserId':
                        user_id = cookie['value']
                if service_token:
                    logged_in = True
                    print("[+] Login succesvol!")
                    break

            # Also detect if redirected away from login page
            if 'account.xiaomi.com' not in current_url and 'passport.xiaomi.com' not in current_url:
                print(f"[*] Redirect gedetecteerd naar: {current_url[:50]}...")
                time.sleep(3)
                cookies = context.cookies()
                for cookie in cookies:
                    if 'token' in cookie['name'].lower() or 'user' in cookie['name'].lower():
                        print(f"[*] Cookie gevonden: {cookie['name']}")
                    if cookie['name'] == 'serviceToken':
                        service_token = cookie['value']
                    if cookie['name'] == 'userId' or cookie['name'] == 'cUserId':
                        user_id = cookie['value']
                if service_token:
                    logged_in = True
                    print("[+] Login succesvol via redirect!")
                    break

            time.sleep(1)

        if not logged_in:
            print("[!] Login timeout - probeer opnieuw")
            browser.close()
            return

        print(f"[+] User ID: {user_id}")

        # Try to get ssecurity from the page or make another request
        # For now, we'll try to use the existing session to fetch devices directly

        print()
        print("[*] Ophalen apparaten...")

        # Navigate to device list API and capture response
        regions = ["de", "cn", "us", "ru", "sg", "tw", "in", "i2"]
        all_devices = []

        for region in regions:
            print(f"[*] Scannen regio: {region}...")

            # Try direct API call through the browser
            api_url = f"https://{'' if region == 'cn' else region + '.'}api.io.mi.com/app/home/device_list"

            try:
                result = page.evaluate(f'''
                    async () => {{
                        try {{
                            const response = await fetch("{api_url}", {{
                                method: "POST",
                                headers: {{
                                    "Content-Type": "application/x-www-form-urlencoded"
                                }},
                                body: "data=%7B%22getVirtualModel%22%3Afalse%2C%22getHuamiDevices%22%3A0%7D",
                                credentials: "include"
                            }});
                            return await response.json();
                        }} catch (e) {{
                            return {{"error": e.toString()}};
                        }}
                    }}
                ''')

                if result and result.get("code") == 0:
                    devices = result.get("result", {}).get("list", [])
                    if devices:
                        print(f"[+] {len(devices)} apparaten gevonden in {region}")
                        for d in devices:
                            d['_region'] = region
                        all_devices.extend(devices)
                    else:
                        print(f"[-] Geen apparaten in {region}")
                elif result.get("error"):
                    print(f"[!] API error in {region}")
                else:
                    print(f"[-] Geen toegang tot {region}")

            except Exception as e:
                print(f"[!] Fout bij {region}: {e}")

        browser.close()

        if not all_devices:
            print("\n[!] Geen apparaten gevonden")
            print("[!] Tip: Controleer of je apparaten zichtbaar zijn in de Mi Home app")
            return

        # Display results
        print("\n" + "=" * 60)
        print(f"GEVONDEN APPARATEN ({len(all_devices)})")
        print("=" * 60)

        for i, device in enumerate(all_devices, 1):
            print(f"\n--- Apparaat {i} ---")
            print(f"Naam:   {device.get('name', 'Onbekend')}")
            print(f"Model:  {device.get('model', 'Onbekend')}")
            print(f"Regio:  {device.get('_region', '?')}")
            print(f"DID:    {device.get('did', 'N/A')}")
            print(f"MAC:    {device.get('mac', 'N/A')}")
            print(f"IP:     {device.get('localip', 'N/A')}")

            token = device.get('token', '')
            if token and len(token) >= 32:
                print(f"Token:  {token[:32]}{'...' if len(token) > 32 else ''}")
            else:
                print("Token:  Niet beschikbaar")

        # Export
        filename = "xiaomi_devices.json"
        export_data = []
        for device in all_devices:
            export_data.append({
                "name": device.get("name", ""),
                "model": device.get("model", ""),
                "ip": device.get("localip", ""),
                "token": device.get("token", ""),
                "mac": device.get("mac", ""),
                "did": device.get("did", ""),
                "region": device.get("_region", ""),
            })

        with open(filename, "w", encoding="utf-8") as f:
            json.dump(export_data, f, indent=2, ensure_ascii=False)

        print(f"\n[+] Geexporteerd naar: {filename}")
        print("\n[+] Klaar! Gebruik IP en token in Homey.")


if __name__ == "__main__":
    main()
