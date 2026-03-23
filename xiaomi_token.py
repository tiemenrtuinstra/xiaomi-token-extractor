#!/usr/bin/env python3
"""
Xiaomi Mi Home Token Extractor
Haalt IP-adressen en tokens op van Xiaomi apparaten voor gebruik met Homey.
"""

import argparse
import hashlib
import json
import os
import random
import string
import sys
import time
from getpass import getpass

import requests


class XiaomiCloud:
    """Client voor de Xiaomi Cloud API."""

    REGIONS = {
        "cn": "China",
        "de": "Europa (Germany)",
        "us": "Amerika",
        "ru": "Rusland",
        "tw": "Taiwan",
        "sg": "Singapore",
        "in": "India",
        "i2": "India 2",
    }

    def __init__(self):
        self.session = requests.Session()
        self.user_id = None
        self.service_token = None
        self.ssecurity = None
        self.agent_id = self._generate_agent_id()
        self.device_id = self._generate_device_id()
        self.useragent = f"Android-7.1.1-1.0.0-ONEPLUS A]3010-136-{self.agent_id} APP/xiaomi.smarthome APPV/62830"
        self.locale = "en"

    def _generate_agent_id(self):
        """Genereer een random agent ID."""
        return ''.join(random.choices(string.ascii_uppercase + string.digits, k=13))

    def _generate_device_id(self):
        """Genereer een random device ID."""
        return ''.join(random.choices(string.ascii_letters + string.digits, k=6))

    def _get_sign_data(self, path, data, ssecurity):
        """Genereer signature voor API requests."""
        nonce = self._generate_nonce()
        signed_nonce = self._signed_nonce(ssecurity, nonce)
        signature = self._generate_signature(path, signed_nonce, nonce, data)
        return {"signature": signature, "_nonce": nonce, "data": data}

    def _generate_nonce(self):
        """Genereer een nonce voor signing."""
        millis = int(round(time.time() * 1000))
        nonce_bytes = random.randbytes(8) + (millis // 60000).to_bytes(4, 'big')
        import base64
        return base64.b64encode(nonce_bytes).decode()

    def _signed_nonce(self, ssecurity, nonce):
        """Genereer een signed nonce."""
        import base64
        hash_object = hashlib.sha256(base64.b64decode(ssecurity) + base64.b64decode(nonce))
        return base64.b64encode(hash_object.digest()).decode()

    def _generate_signature(self, path, signed_nonce, nonce, data):
        """Genereer request signature."""
        import base64
        import hmac
        sign_string = f"{path}&{signed_nonce}&{nonce}&data={data}"
        signature = hmac.new(
            base64.b64decode(signed_nonce),
            sign_string.encode(),
            hashlib.sha256
        )
        return base64.b64encode(signature.digest()).decode()

    def login(self, username, password):
        """Log in op Xiaomi Cloud."""
        print("\n[*] Inloggen op Xiaomi Cloud...")

        # Stap 1: Verkrijg login sign
        sign_url = "https://account.xiaomi.com/pass/serviceLogin?sid=xiaomiio&_json=true"
        headers = {
            "User-Agent": self.useragent,
            "Content-Type": "application/x-www-form-urlencoded",
        }

        response = self.session.get(sign_url, headers=headers)

        if response.status_code != 200:
            print(f"[!] Fout bij ophalen login pagina: {response.status_code}")
            return False

        try:
            # Verwijder ")]}'\n" prefix van response
            json_text = response.text
            if json_text.startswith("&&&START&&&"):
                json_text = json_text[11:]
            json_text = json_text.replace(")]}'\n", "")
            sign_data = json.loads(json_text)
        except json.JSONDecodeError as e:
            print(f"[!] Kon login data niet parsen: {e}")
            print(f"[DEBUG] Response: {response.text[:500]}")
            return False

        # Stap 2: Login met credentials
        login_url = "https://account.xiaomi.com/pass/serviceLoginAuth2"

        password_hash = hashlib.md5(password.encode()).hexdigest().upper()

        login_data = {
            "sid": "xiaomiio",
            "hash": password_hash,
            "callback": "https://sts.api.io.mi.com/sts",
            "qs": sign_data.get("qs", ""),
            "_sign": sign_data.get("_sign", ""),
            "user": username,
            "_json": "true",
        }

        response = self.session.post(login_url, headers=headers, data=login_data)

        try:
            json_text = response.text
            if json_text.startswith("&&&START&&&"):
                json_text = json_text[11:]
            json_text = json_text.replace(")]}'\n", "")
            login_response = json.loads(json_text)
        except json.JSONDecodeError as e:
            print(f"[!] Kon login response niet parsen: {e}")
            print(f"[DEBUG] Response: {response.text[:500]}")
            return False

        if "location" not in login_response or login_response.get("code") != 0:
            error_msg = login_response.get("desc", "Onbekende fout")
            error_code = login_response.get("code", "?")
            print(f"[!] Login mislukt: {error_msg} (code: {error_code})")
            if "notificationUrl" in login_response:
                print("[!] Mogelijk is 2FA verificatie nodig. Log eerst in via de Mi Home app.")
            return False

        # Stap 3: Verkrijg service token
        self.user_id = login_response.get("userId")
        self.ssecurity = login_response.get("ssecurity")

        token_url = login_response.get("location")
        if not token_url:
            print("[!] Geen location URL in response")
            code = login_response.get('code', '?')
            # Toon alle keys in de response
            keys = list(login_response.keys())
            print(f"[!] Code: {code}, Keys in response: {keys}")
            if 'notificationUrl' in login_response:
                print("[!] 2FA verificatie nodig!")
            if 'captchaUrl' in login_response:
                print("[!] Captcha verificatie nodig!")
            return False

        response = self.session.get(token_url, headers=headers)

        self.service_token = self.session.cookies.get("serviceToken")

        if not self.service_token:
            print("[!] Kon service token niet verkrijgen")
            return False

        print(f"[+] Succesvol ingelogd als user ID: {self.user_id}")
        return True

    def get_devices(self, region="de"):
        """Haal apparaten op voor een specifieke regio."""
        if not self.service_token:
            print("[!] Niet ingelogd")
            return []

        url = f"https://{'' if region == 'cn' else region + '.'}api.io.mi.com/app/home/device_list"

        headers = {
            "User-Agent": self.useragent,
            "x-xiaomi-protocal-flag-cli": "PROTOCAL-HTTP2",
            "Content-Type": "application/x-www-form-urlencoded",
            "Cookie": f"userId={self.user_id};serviceToken={self.service_token}",
        }

        data = '{"getVirtualModel":false,"getHuamiDevices":0}'

        params = self._get_sign_data("/home/device_list", data, self.ssecurity)

        try:
            response = self.session.post(url, headers=headers, data=params, timeout=10)
            result = response.json()

            if result.get("code") == 0:
                return result.get("result", {}).get("list", [])
            else:
                return []
        except Exception as e:
            print(f"[!] Fout bij ophalen apparaten voor regio {region}: {e}")
            return []


def format_token(token):
    """Format token voor weergave."""
    if not token:
        return "Niet beschikbaar"
    # Sommige tokens zijn hex encoded, sommige base64
    if len(token) == 32:
        return token
    elif len(token) == 96:
        # Dit is waarschijnlijk een encrypted token, toon de eerste 32 karakters
        return token[:32] + "... (encrypted)"
    return token


def main():
    """Hoofdprogramma."""
    # Parse command line arguments
    parser = argparse.ArgumentParser(description="Xiaomi Mi Home Token Extractor")
    parser.add_argument("-u", "--username", help="Xiaomi account (email/telefoonnummer)")
    parser.add_argument("-p", "--password", help="Wachtwoord")
    parser.add_argument("-r", "--region", default="de", help="Regio's (komma gescheiden), 'all', of 'de' voor Nederland/Europa")
    parser.add_argument("-e", "--export", action="store_true", help="Automatisch exporteren naar JSON")
    args = parser.parse_args()

    print("=" * 60)
    print("   Xiaomi Mi Home Token Extractor")
    print("   Voor gebruik met Homey")
    print("=" * 60)
    print()
    print("Dit programma haalt de IP-adressen en tokens op van je")
    print("Xiaomi apparaten via de Xiaomi Cloud.")
    print()

    # Gebruik command line args of vraag interactief
    if args.username:
        username = args.username
    else:
        print("BELANGRIJK: Gebruik je Xiaomi/Mi account gegevens")
        print("(dezelfde als in de Mi Home app)")
        print()
        username = input("Xiaomi account (email/telefoonnummer): ").strip()

    if args.password:
        password = args.password
    else:
        password = getpass("Wachtwoord: ")

    if not username or not password:
        print("[!] Gebruikersnaam en wachtwoord zijn verplicht")
        return

    # Login
    cloud = XiaomiCloud()
    if not cloud.login(username, password):
        print("\n[!] Kon niet inloggen. Controleer je gegevens.")
        print("[!] Tips:")
        print("    - Controleer of je username/password correct zijn")
        print("    - Als je 2FA hebt, log eerst in via de Mi Home app")
        print("    - Probeer in te loggen op i.mi.com om je account te verifiëren")
        return

    # Bepaal regio's
    region_input = args.region.lower()

    if not args.username:
        # Toon beschikbare regio's alleen in interactieve mode
        print("\n" + "=" * 60)
        print("Beschikbare regio's:")
        for code, name in XiaomiCloud.REGIONS.items():
            print(f"  {code}: {name}")
        print("=" * 60)
        print("\nWelke regio's wil je scannen?")
        region_input = input("Voer regio codes in gescheiden door komma (of 'all' voor alle): ").strip().lower()

    if region_input == "all":
        regions = list(XiaomiCloud.REGIONS.keys())
    else:
        regions = [r.strip() for r in region_input.split(",") if r.strip() in XiaomiCloud.REGIONS]

    if not regions:
        print("[!] Geen geldige regio's geselecteerd, gebruik 'de' (Europa)")
        regions = ["de"]

    # Haal apparaten op per regio
    all_devices = []

    for region in regions:
        print(f"\n[*] Scannen regio: {XiaomiCloud.REGIONS.get(region, region)}...")
        devices = cloud.get_devices(region)

        if devices:
            print(f"[+] {len(devices)} apparaten gevonden in {region}")
            for device in devices:
                device["_region"] = region
            all_devices.extend(devices)
        else:
            print(f"[-] Geen apparaten gevonden in {region}")

    if not all_devices:
        print("\n[!] Geen apparaten gevonden in de geselecteerde regio's")
        return

    # Toon resultaten
    print("\n" + "=" * 60)
    print(f"GEVONDEN APPARATEN ({len(all_devices)} totaal)")
    print("=" * 60)

    for i, device in enumerate(all_devices, 1):
        name = device.get("name", "Onbekend")
        model = device.get("model", "Onbekend")
        ip = device.get("localip", "Niet beschikbaar")
        token = device.get("token", "")
        mac = device.get("mac", "Niet beschikbaar")
        did = device.get("did", "Niet beschikbaar")
        region = device.get("_region", "?")

        print(f"\n--- Apparaat {i} ---")
        print(f"Naam:   {name}")
        print(f"Model:  {model}")
        print(f"Regio:  {region}")
        print(f"DID:    {did}")
        print(f"MAC:    {mac}")
        print(f"IP:     {ip}")
        print(f"Token:  {format_token(token)}")

    # Exporteer naar bestand
    print("\n" + "=" * 60)

    if args.export:
        do_export = True
    elif args.username:
        # Non-interactive mode zonder --export flag
        do_export = False
    else:
        export = input("Wil je de resultaten exporteren naar een bestand? (j/n): ").strip().lower()
        do_export = export == "j"

    if do_export:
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

        print(f"[+] Resultaten geëxporteerd naar: {filename}")

    print("\n[+] Klaar! Gebruik de token en IP in Homey om je apparaten te koppelen.")
    print("[*] Tip: In Homey, zoek naar 'Xiaomi Mi Home' app en voer daar het IP en token in.")


if __name__ == "__main__":
    main()
