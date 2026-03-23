#!/usr/bin/env python3
"""
Xiaomi Mi Home Token Extractor v2
Gebruikt de micloud library voor betere compatibiliteit.
"""

import argparse
import json
import sys

from micloud import MiCloud
from micloud.micloudexception import MiCloudAccessDenied


def main():
    parser = argparse.ArgumentParser(description="Xiaomi Mi Home Token Extractor")
    parser.add_argument("-u", "--username", required=True, help="Xiaomi account")
    parser.add_argument("-p", "--password", required=True, help="Wachtwoord")
    parser.add_argument("-r", "--region", default="de", help="Regio (cn, de, us, ru, tw, sg, in, i2)")
    args = parser.parse_args()

    print("=" * 60)
    print("   Xiaomi Mi Home Token Extractor v2")
    print("   Voor gebruik met Homey")
    print("=" * 60)
    print()

    # Login
    print(f"[*] Inloggen als {args.username}...")

    try:
        mc = MiCloud(args.username, args.password)
        mc.login()
        print("[+] Login succesvol!")
    except MiCloudAccessDenied as e:
        print(f"[!] Login mislukt: {e}")
        print("[!] Tips:")
        print("    - Controleer username/password")
        print("    - Als je 2FA hebt, probeer eerst in te loggen via Mi Home app")
        return
    except Exception as e:
        print(f"[!] Fout: {e}")
        return

    # Haal apparaten op
    regions = ["cn", "de", "us", "ru", "tw", "sg", "in", "i2"] if args.region == "all" else [args.region]

    all_devices = []

    for region in regions:
        print(f"\n[*] Ophalen apparaten voor regio: {region}...")
        try:
            devices = mc.get_devices(country=region)
            if devices:
                print(f"[+] {len(devices)} apparaten gevonden in {region}")
                for d in devices:
                    d['_region'] = region
                all_devices.extend(devices)
            else:
                print(f"[-] Geen apparaten in {region}")
        except Exception as e:
            print(f"[!] Fout bij {region}: {e}")

    if not all_devices:
        print("\n[!] Geen apparaten gevonden")
        return

    # Toon resultaten
    print("\n" + "=" * 60)
    print(f"GEVONDEN APPARATEN ({len(all_devices)} totaal)")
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
        if token:
            print(f"Token:  {token}")
        else:
            print("Token:  Niet beschikbaar (mogelijk encrypted)")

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

    print(f"\n[+] Resultaten geexporteerd naar: {filename}")
    print("\n[+] Klaar! Gebruik IP en token in Homey.")


if __name__ == "__main__":
    main()
