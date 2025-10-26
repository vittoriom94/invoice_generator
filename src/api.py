import requests


def get_currency_rate(from_currency: str, to_currency: str) -> float:
    response = requests.get(
        f"https://api.frankfurter.app/latest?from={from_currency}&to={to_currency}"
    )
    if response.status_code != 200:
        raise Exception("Failed to get currency rate")
    data = response.json()
    return data["rates"][to_currency]
