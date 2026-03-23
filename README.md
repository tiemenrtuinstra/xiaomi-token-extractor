# Xiaomi Mi Home Token Extractor

Haal IP-adressen en tokens op van je Xiaomi/Mi Home apparaten voor gebruik met Homey.

## Installatie

### Vereisten
- Python 3.8 of hoger
- pip (Python package manager)

### Stappen

1. Open een terminal/command prompt

2. Ga naar de project directory:
   ```bash
   cd C:\xampp\htdocs\xiaomi-token-extractor
   ```

3. Installeer de dependencies:
   ```bash
   pip install -r requirements.txt
   ```

## Gebruik

1. Start het script:
   ```bash
   python xiaomi_token.py
   ```

2. Voer je Xiaomi account gegevens in (dezelfde als in de Mi Home app)

3. Selecteer de regio's die je wilt scannen:
   - `de` - Europa (Germany) - **meest gebruikelijk voor Nederland/Belgie**
   - `cn` - China
   - `us` - Amerika
   - `sg` - Singapore
   - Of typ `all` om alle regio's te scannen

4. Het script toont alle gevonden apparaten met:
   - Naam
   - Model
   - IP-adres
   - Token

5. Optioneel: Exporteer de resultaten naar `xiaomi_devices.json`

## Koppelen met Homey

1. Installeer de "Xiaomi Mi Home" app in Homey
2. Ga naar Apparaten > Voeg apparaat toe
3. Selecteer Xiaomi Mi Home
4. Kies je apparaat type
5. Voer het **IP-adres** en **Token** in die je met dit script hebt opgehaald

## Probleemoplossing

### "Login mislukt"
- Controleer of je username en wachtwoord correct zijn
- Als je 2-factor authenticatie hebt ingeschakeld, moet je mogelijk eerst inloggen via de Mi Home app
- Probeer in te loggen op https://i.mi.com om je account te verifiëren

### "Geen apparaten gevonden"
- Zorg dat je de juiste regio selecteert (meestal `de` voor Europa)
- Controleer of je apparaten zichtbaar zijn in de Mi Home app

### Token is "encrypted" of niet 32 karakters
- Sommige nieuwere apparaten gebruiken encrypted tokens
- Probeer de Homey app - sommige ondersteunen ook encrypted tokens
- Als alternatief: reset het apparaat en koppel opnieuw met een oudere versie van de Mi Home app

## Ondersteunde regio's

| Code | Regio |
|------|-------|
| cn | China |
| de | Europa (Germany) |
| us | Amerika |
| ru | Rusland |
| tw | Taiwan |
| sg | Singapore |
| in | India |
| i2 | India 2 |

## Veiligheid

- Je wachtwoord wordt alleen lokaal gebruikt om in te loggen op de Xiaomi Cloud
- Geen gegevens worden opgeslagen of verstuurd naar derden
- Het `xiaomi_devices.json` bestand bevat gevoelige tokens - bewaar dit veilig!

## Licentie

MIT License - Vrij te gebruiken en aan te passen.
