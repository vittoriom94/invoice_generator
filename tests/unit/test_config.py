import pytest
from unittest.mock import patch, MagicMock
from pydantic import ValidationError

from config import get_config
from models.config import Config, Plugin


@pytest.mark.unit
class TestConfigLoading:
    """Tests for configuration loading"""

    def test_get_config_singleton(self, sample_config):
        """Test that get_config returns the same instance (singleton pattern)"""
        valid_config_dict = {
            "default_currency": "USD",
            "default_invoice_amount": 5000.00,
            "employee": {
                "name": "John",
                "surname": "Doe",
                "address": {
                    "street": "123 Main St",
                    "city": "New York",
                    "zip_code": "10001",
                    "state": "NY",
                    "country": "USA",
                },
                "email": "john.doe@example.com",
                "phone": "+1234567890",
                "bank": {
                    "name": "Test Bank",
                    "account": "US1234567890123456",
                    "routing": "TESTBIC123",
                },
                "vat_number": "VAT123456",
            },
            "employer": {
                "name": "Jane Smith",
                "company": "Acme Corp",
                "address": {
                    "street": "123 Main St",
                    "city": "New York",
                    "zip_code": "10001",
                    "state": "NY",
                    "country": "USA",
                },
            },
            "plugins": [],
        }

        with patch("src.constants.CONFIG", valid_config_dict):
            # First call
            config1 = get_config()

            # Second call
            config2 = get_config()

            # Should be the same instance
            assert config1 is config2

    def test_get_config_loads_from_constants(self):
        """Test that get_config loads configuration from constants.CONFIG"""
        valid_config_dict = {
            "default_currency": "EUR",
            "default_invoice_amount": 6000.00,
            "employee": {
                "name": "Alice",
                "surname": "Johnson",
                "address": {
                    "street": "456 Elm St",
                    "city": "Paris",
                    "zip_code": "75001",
                    "state": "IDF",
                    "country": "France",
                },
                "email": "alice@example.com",
                "phone": "+33123456789",
                "bank": {
                    "name": "Euro Bank",
                    "account": "FR1234567890",
                    "routing": "EUROBIC",
                },
                "vat_number": "VATEFR123",
            },
            "employer": {
                "name": "Bob Manager",
                "company": "Tech Corp",
                "address": {
                    "street": "789 Oak St",
                    "city": "Paris",
                    "zip_code": "75002",
                    "state": "IDF",
                    "country": "France",
                },
            },
            "plugins": [],
        }

        with patch("config.CONFIG", valid_config_dict):
            config = get_config()

            assert config.default_currency == "EUR"
            assert config.default_invoice_amount == 6000.00
            assert config.employee.name == "Alice"
            assert config.employee.surname == "Johnson"
            assert config.employer.company == "Tech Corp"

    def test_config_validation_success(self):
        """Test that valid configuration passes validation"""
        valid_config_dict = {
            "default_currency": "USD",
            "default_invoice_amount": 5000.00,
            "employee": {
                "name": "John",
                "surname": "Doe",
                "address": {
                    "street": "123 Main St",
                    "city": "New York",
                    "zip_code": "10001",
                    "state": "NY",
                    "country": "USA",
                },
                "email": "john.doe@example.com",
                "phone": "+1234567890",
                "bank": {
                    "name": "Test Bank",
                    "account": "US1234567890123456",
                    "routing": "TESTBIC123",
                },
                "vat_number": "VAT123456",
            },
            "employer": {
                "name": "Jane Smith",
                "company": "Acme Corp",
                "address": {
                    "street": "123 Main St",
                    "city": "New York",
                    "zip_code": "10001",
                    "state": "NY",
                    "country": "USA",
                },
            },
            "plugins": [],
        }

        # Should not raise an exception
        config = Config.model_validate(valid_config_dict)
        assert config.default_currency == "USD"

    def test_config_validation_missing_required_field(self):
        """Test that missing required fields fail validation"""
        invalid_config_dict = {
            "default_currency": "USD",
            # Missing default_invoice_amount
            "employee": {
                "name": "John",
                "surname": "Doe",
                "address": {
                    "street": "123 Main St",
                    "city": "New York",
                    "zip_code": "10001",
                    "state": "NY",
                    "country": "USA",
                },
                "email": "john.doe@example.com",
                "phone": "+1234567890",
                "bank": {
                    "name": "Test Bank",
                    "account": "US1234567890123456",
                    "routing": "TESTBIC123",
                },
                "vat_number": "VAT123456",
            },
            "employer": {
                "name": "Jane Smith",
                "company": "Acme Corp",
                "address": {
                    "street": "123 Main St",
                    "city": "New York",
                    "zip_code": "10001",
                    "state": "NY",
                    "country": "USA",
                },
            },
            "plugins": [],
        }

        with pytest.raises(ValidationError):
            Config.model_validate(invalid_config_dict)


@pytest.mark.unit
class TestPluginDiscovery:
    """Tests for plugin discovery and validation"""

    def test_plugin_validation_module_not_found(self):
        """Test that plugin validation fails when module is not found"""
        plugin_dict = {
            "name": "nonexistent_plugin",
            "enabled": True,
            "order": 1,
            "config": {},
        }

        with pytest.raises(ValueError, match="Plugin nonexistent_plugin not found"):
            Plugin.model_validate(plugin_dict)

    def test_plugin_validation_no_run_function(self):
        """Test that plugin validation fails when run function is missing"""
        plugin_dict = {
            "name": "test_plugin_no_run",
            "enabled": True,
            "order": 1,
            "config": {},
        }

        # Mock a module without a run function
        mock_module = MagicMock()
        del mock_module.run  # Ensure run attribute doesn't exist

        with patch("importlib.import_module", return_value=mock_module):
            with pytest.raises(ValueError, match="does not have a run function"):
                Plugin.model_validate(plugin_dict)

    def test_plugin_validation_success(self):
        """Test that plugin validation succeeds with valid plugin"""
        plugin_dict = {
            "name": "email",
            "enabled": True,
            "order": 1,
            "config": {
                "send": False,
                "recipient": "test@example.com",
                "email_password_secret": "SECRET",
            },
        }

        # Mock the email plugin module
        mock_module = MagicMock()
        mock_module.run = MagicMock()

        with patch("importlib.import_module", return_value=mock_module):
            plugin = Plugin.model_validate(plugin_dict)

            assert plugin.name == "email"
            assert plugin.enabled is True
            assert plugin.order == 1
            assert plugin.run is mock_module.run

    def test_plugin_name_required(self):
        """Test that plugin name is required"""
        plugin_dict = {
            # Missing name
            "enabled": True,
            "order": 1,
            "config": {},
        }

        with pytest.raises(ValueError, match="Plugin name is required"):
            Plugin.model_validate(plugin_dict)
