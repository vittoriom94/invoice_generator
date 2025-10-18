import pytest
from unittest.mock import patch, MagicMock
import requests

from api import get_currency_rate


@pytest.mark.unit
class TestCurrencyAPI:
    """Tests for currency conversion API"""

    @patch("api.requests.get")
    def test_get_currency_rate_success(self, mock_get):
        """Test successful currency rate retrieval"""
        # Mock the API response
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "rates": {
                "USD": 1.12
            }
        }
        mock_get.return_value = mock_response

        # Call the function
        rate = get_currency_rate("EUR", "USD")

        # Assertions
        assert rate == 1.12
        mock_get.assert_called_once_with("https://api.frankfurter.app/latest?from=EUR&to=USD")

    @patch("api.requests.get")
    def test_get_currency_rate_different_currencies(self, mock_get):
        """Test currency rate for different currency pairs"""
        # Mock the API response
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "rates": {
                "GBP": 0.85
            }
        }
        mock_get.return_value = mock_response

        # Call the function
        rate = get_currency_rate("EUR", "GBP")

        # Assertions
        assert rate == 0.85
        mock_get.assert_called_once_with("https://api.frankfurter.app/latest?from=EUR&to=GBP")

    @patch("api.requests.get")
    def test_get_currency_rate_api_error_non_200(self, mock_get):
        """Test handling of non-200 status codes from API"""
        # Mock a failed API response
        mock_response = MagicMock()
        mock_response.status_code = 404
        mock_get.return_value = mock_response

        # Should raise an exception
        with pytest.raises(Exception, match="Failed to get currency rate"):
            get_currency_rate("EUR", "USD")

    @patch("api.requests.get")
    def test_get_currency_rate_api_error_500(self, mock_get):
        """Test handling of 500 server error from API"""
        # Mock a server error response
        mock_response = MagicMock()
        mock_response.status_code = 500
        mock_get.return_value = mock_response

        # Should raise an exception
        with pytest.raises(Exception, match="Failed to get currency rate"):
            get_currency_rate("EUR", "USD")

    @patch("api.requests.get")
    def test_get_currency_rate_network_error(self, mock_get):
        """Test handling of network errors"""
        # Mock a network error
        mock_get.side_effect = requests.exceptions.ConnectionError("Network error")

        # Should propagate the exception
        with pytest.raises(requests.exceptions.ConnectionError):
            get_currency_rate("EUR", "USD")

    @patch("api.requests.get")
    def test_get_currency_rate_timeout(self, mock_get):
        """Test handling of timeout errors"""
        # Mock a timeout
        mock_get.side_effect = requests.exceptions.Timeout("Request timed out")

        # Should propagate the exception
        with pytest.raises(requests.exceptions.Timeout):
            get_currency_rate("EUR", "USD")

    @patch("api.requests.get")
    def test_get_currency_rate_invalid_json(self, mock_get):
        """Test handling of invalid JSON response"""
        # Mock a response with invalid JSON
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.side_effect = ValueError("Invalid JSON")
        mock_get.return_value = mock_response

        # Should propagate the exception
        with pytest.raises(ValueError):
            get_currency_rate("EUR", "USD")

    @patch("api.requests.get")
    def test_get_currency_rate_missing_rates_key(self, mock_get):
        """Test handling when response is missing rates key"""
        # Mock a response missing the rates key
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {}
        mock_get.return_value = mock_response

        # Should raise KeyError
        with pytest.raises(KeyError):
            get_currency_rate("EUR", "USD")

    @patch("api.requests.get")
    def test_get_currency_rate_missing_target_currency(self, mock_get):
        """Test handling when response is missing the target currency"""
        # Mock a response missing the target currency
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "rates": {
                "GBP": 0.85  # Missing USD
            }
        }
        mock_get.return_value = mock_response

        # Should raise KeyError
        with pytest.raises(KeyError):
            get_currency_rate("EUR", "USD")
