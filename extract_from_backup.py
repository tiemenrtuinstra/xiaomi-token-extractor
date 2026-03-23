#!/usr/bin/env python3
"""
Extract Xiaomi tokens from Mi Home Android backup.

Stappen om een backup te maken:
1. Sluit je Android telefoon aan via USB
2. Schakel USB-debugging in op je telefoon
3. Open een terminal en voer uit:
   adb backup -noapk com.xiaomi.smarthome -f mi_home_backup.ab
4. Bevestig de backup op je telefoon (geen wachtwoord nodig)
5. Voer dit script uit met het backup bestand
"""

import argparse
import json
import os
import re
import sqlite3
import struct
import sys
import tempfile
import zlib
from pathlib import Path


def extract_ab_backup(backup_file, output_dir):
    """Extract Android backup (.ab) file."""
    print(f"[*] Extracten van {backup_file}...")

    with open(backup_file, 'rb') as f:
        # Read header
        header = f.readline().decode('utf-8').strip()
        if header != "ANDROID BACKUP":
            print("[!] Geen geldig Android backup bestand")
            return None

        version = f.readline().decode('utf-8').strip()
        compressed = f.readline().decode('utf-8').strip()
        encryption = f.readline().decode('utf-8').strip()

        print(f"[*] Backup versie: {version}")
        print(f"[*] Gecomprimeerd: {compressed}")
        print(f"[*] Encrypted: {encryption}")

        if encryption != "none":
            print("[!] Backup is encrypted. Maak een nieuwe backup zonder wachtwoord.")
            return None

        # Read compressed data
        data = f.read()

        if compressed == "1":
            try:
                data = zlib.decompress(data)
            except zlib.error as e:
                print(f"[!] Decompressie fout: {e}")
                return None

    # Extract tar archive
    tar_file = os.path.join(output_dir, "backup.tar")
    with open(tar_file, 'wb') as f:
        f.write(data)

    return tar_file


def find_database_in_tar(tar_file, output_dir):
    """Find and extract the miio database from tar."""
    import tarfile

    print("[*] Zoeken naar database in backup...")

    try:
        with tarfile.open(tar_file, 'r') as tar:
            for member in tar.getmembers():
                # Look for the device database
                if 'miio2.db' in member.name or 'device.db' in member.name:
                    print(f"[+] Database gevonden: {member.name}")
                    tar.extract(member, output_dir)
                    return os.path.join(output_dir, member.name)

                # Also check for shared_prefs with tokens
                if 'shared_prefs' in member.name and member.name.endswith('.xml'):
                    tar.extract(member, output_dir)
    except Exception as e:
        print(f"[!] Fout bij lezen tar: {e}")
        return None

    return None


def extract_tokens_from_db(db_path):
    """Extract device tokens from SQLite database."""
    print(f"[*] Lezen van database: {db_path}")

    devices = []

    try:
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()

        # Try different table names
        tables = ['devicerecord', 'device', 'DeviceRecord']

        for table in tables:
            try:
                cursor.execute(f"SELECT * FROM {table}")
                rows = cursor.fetchall()

                # Get column names
                columns = [description[0] for description in cursor.description]

                for row in rows:
                    device = dict(zip(columns, row))
                    devices.append(device)

                if devices:
                    print(f"[+] {len(devices)} apparaten gevonden in tabel {table}")
                    break
            except sqlite3.OperationalError:
                continue

        conn.close()
    except Exception as e:
        print(f"[!] Database fout: {e}")

    return devices


def extract_tokens_from_prefs(prefs_dir):
    """Extract tokens from shared_prefs XML files."""
    devices = []

    for xml_file in Path(prefs_dir).rglob('*.xml'):
        try:
            with open(xml_file, 'r', encoding='utf-8') as f:
                content = f.read()

            # Look for device tokens in XML
            token_matches = re.findall(r'"token"\s*:\s*"([a-fA-F0-9]{32,})"', content)
            ip_matches = re.findall(r'"localip"\s*:\s*"([\d.]+)"', content)

            if token_matches:
                for token in token_matches:
                    devices.append({
                        'token': token,
                        'source': str(xml_file)
                    })
        except Exception:
            continue

    return devices


def main():
    parser = argparse.ArgumentParser(description="Extract Xiaomi tokens from Android backup")
    parser.add_argument("backup_file", nargs='?', help="Path to .ab backup file")
    parser.add_argument("-d", "--database", help="Direct path to miio2.db file")
    args = parser.parse_args()

    print("=" * 60)
    print("   Xiaomi Token Extractor - Backup Methode")
    print("=" * 60)
    print()

    if args.database:
        # Direct database file
        devices = extract_tokens_from_db(args.database)
    elif args.backup_file:
        # Android backup file
        with tempfile.TemporaryDirectory() as temp_dir:
            tar_file = extract_ab_backup(args.backup_file, temp_dir)
            if not tar_file:
                return

            db_path = find_database_in_tar(tar_file, temp_dir)
            if db_path:
                devices = extract_tokens_from_db(db_path)
            else:
                print("[!] Database niet gevonden in backup")
                devices = []
    else:
        print("Gebruik:")
        print()
        print("  Methode 1 - Via Android Backup:")
        print("  ================================")
        print("  1. Schakel USB-debugging in op je Android telefoon")
        print("  2. Sluit telefoon aan via USB en accepteer debugging")
        print("  3. Voer uit in terminal:")
        print('     adb backup -noapk com.xiaomi.smarthome -f mi_home_backup.ab')
        print("  4. Bevestig backup op telefoon (GEEN wachtwoord)")
        print("  5. Voer uit:")
        print("     python extract_from_backup.py mi_home_backup.ab")
        print()
        print("  Methode 2 - Via Rooted telefoon:")
        print("  =================================")
        print("  1. Kopieer /data/data/com.xiaomi.smarthome/databases/miio2.db")
        print("  2. Voer uit:")
        print("     python extract_from_backup.py -d miio2.db")
        print()
        print("  Methode 3 - Via Mi Home app versie 5.4.54:")
        print("  ==========================================")
        print("  1. Installeer Mi Home versie 5.4.54 of ouder")
        print("  2. Log in en synchroniseer apparaten")
        print("  3. Maak een backup zoals in Methode 1")
        print()
        return

    if not devices:
        print("\n[!] Geen apparaten gevonden")
        return

    # Display results
    print("\n" + "=" * 60)
    print(f"GEVONDEN APPARATEN ({len(devices)})")
    print("=" * 60)

    for i, device in enumerate(devices, 1):
        print(f"\n--- Apparaat {i} ---")
        for key, value in device.items():
            if key.startswith('_'):
                continue
            print(f"{key}: {value}")

    # Export
    filename = "xiaomi_devices.json"
    with open(filename, "w", encoding="utf-8") as f:
        json.dump(devices, f, indent=2, ensure_ascii=False, default=str)
    print(f"\n[+] Geexporteerd naar: {filename}")


if __name__ == "__main__":
    main()
