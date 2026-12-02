"""Klijent za Open-Meteo (https://open-meteo.com). Besplatan, bez ključa."""
import requests

API_URL = "https://api.open-meteo.com/v1/forecast"
TIMEOUT_SECONDS = 5  # po specifikaciji: duže čekanje se računa kao greška

CURRENT = "temperature_2m,wind_speed_10m,precipitation,visibility,weather_code"
HOURLY = "wind_speed_10m,precipitation,weather_code"
DAILY = "temperature_2m_max,temperature_2m_min,precipitation_sum,wind_speed_10m_max,weather_code"


class WeatherError(Exception):
    """Open-Meteo nije vratio upotrebljiv odgovor (mreža, vreme čekanja, loš odgovor)."""


class WeatherUnavailable(Exception):
    """Nema ni sveže ni rezervne prognoze, a servis ne radi."""


def fetch_forecast(lat: float, lon: float, http_get=requests.get) -> dict:
    """Vraća trenutne uslove, prognozu za 3 dana i satnu prognozu za 24 h."""
    params = {
        "latitude": lat,
        "longitude": lon,
        "current": CURRENT,
        "hourly": HOURLY,
        "daily": DAILY,
        "forecast_days": 3,
        "timezone": "auto",
    }
    try:
        response = http_get(API_URL, params=params, timeout=TIMEOUT_SECONDS)
        response.raise_for_status()
        return parse_forecast(response.json())
    except WeatherError:
        raise
    except Exception as error:  # requests greške, loš JSON, nedostaju polja
        raise WeatherError(f"Open-Meteo: {error}") from error


def parse_forecast(raw: dict) -> dict:
    current = raw["current"]
    hourly, daily = raw["hourly"], raw["daily"]
    # Open-Meteo vraca sate od ponoci; za "narednih 24 h" krecemo od tekuceg sata
    start = 0
    if current_time := current.get("time"):
        hour = current_time[:13] + ":00"
        start = next((i for i, t in enumerate(hourly["time"]) if t >= hour), 0)
    return {
        "current": {
            "temperature": current["temperature_2m"],
            "wind_speed": current["wind_speed_10m"],
            "precipitation": current["precipitation"],
            "visibility": current.get("visibility"),
            "weather_code": current["weather_code"],
        },
        "hourly": [
            {
                "time": hourly["time"][i],
                "wind_speed": hourly["wind_speed_10m"][i],
                "precipitation": hourly["precipitation"][i],
                "weather_code": hourly["weather_code"][i],
            }
            for i in range(start, min(start + 24, len(hourly["time"])))
        ],
        "daily": [
            {
                "date": daily["time"][i],
                "temp_min": daily["temperature_2m_min"][i],
                "temp_max": daily["temperature_2m_max"][i],
                "precipitation": daily["precipitation_sum"][i],
                "wind_max": daily["wind_speed_10m_max"][i],
                "weather_code": daily["weather_code"][i],
            }
            for i in range(len(daily["time"]))
        ],
    }
