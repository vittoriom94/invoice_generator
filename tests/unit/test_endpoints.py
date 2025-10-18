import pytest
from fastapi.testclient import TestClient
from unittest.mock import patch, AsyncMock, mock_open
import datetime
from io import BytesIO

from server import app
from models.requests import InvoicePostData


@pytest.fixture
def client():
    """Fixture for FastAPI test client"""
    return TestClient(app)


@pytest.mark.unit
class TestIndexEndpoint:
    """Tests for the GET / endpoint"""

    def test_index_returns_html(self, client):
        """Test that the index endpoint returns HTML content"""

        test_html_content = "<html><body>Test Index Page</body></html>"

        with patch("builtins.open", mock_open(read_data=test_html_content)):
            response = client.get("/")

            assert response.status_code == 200
            assert response.text == test_html_content
            assert "text/html" in response.headers.get("content-type", "")


@pytest.mark.unit
class TestGenerateInvoiceEndpoint:
    """Tests for the POST /generate_invoice endpoint"""

    @patch("server.get_config")
    @patch("server.invoice_generator.generate_invoice")
    def test_generate_invoice_without_files(
        self, mock_generate, mock_get_config, client, sample_config, sample_pdf_bytes
    ):
        """Test invoice generation without file uploads"""
        # Setup mocks
        mock_get_config.return_value = sample_config
        mock_generate.return_value = (sample_pdf_bytes, "Invoice_John_Doe_20240131.pdf")

        # Mock plugins to prevent actual execution
        for plugin in sample_config.plugins:
            plugin.run = AsyncMock()

        # Prepare request data
        invoice_data = InvoicePostData(
            startDate=datetime.date(2024, 1, 1),
            endDate=datetime.date(2024, 1, 31),
            currentDate=datetime.date(2024, 1, 31),
            reimbursements=[],
        )

        # Mock convert_currency to avoid API calls
        with patch.object(InvoicePostData, "convert_currency"):
            response = client.post(
                "/generate_invoice", data={"data": invoice_data.model_dump_json()}
            )

        # Assertions
        assert response.status_code == 200
        assert response.content == sample_pdf_bytes
        assert "attachment" in response.headers["content-disposition"]
        assert (
            "Invoice_John_Doe_20240131.pdf" in response.headers["content-disposition"]
        )

        # Verify invoice generator was called
        mock_generate.assert_called_once()

    @patch("server.get_config")
    @patch("server.invoice_generator.generate_invoice")
    def test_generate_invoice_with_files(
        self, mock_generate, mock_get_config, client, sample_config, sample_pdf_bytes
    ):
        """Test invoice generation with file uploads"""
        # Setup mocks
        mock_get_config.return_value = sample_config
        mock_generate.return_value = (sample_pdf_bytes, "Invoice_John_Doe_20240131.pdf")

        # Mock plugins
        for plugin in sample_config.plugins:
            plugin.run = AsyncMock()

        # Prepare request with file
        invoice_data = InvoicePostData(
            startDate=datetime.date(2024, 1, 1),
            endDate=datetime.date(2024, 1, 31),
            currentDate=datetime.date(2024, 1, 31),
            reimbursements=[],
        )

        test_file = BytesIO(b"test file content")

        with patch.object(InvoicePostData, "convert_currency"):
            response = client.post(
                "/generate_invoice",
                data={"data": invoice_data.model_dump_json()},
                files={"files": ("receipt.pdf", test_file, "application/pdf")},
            )

        assert response.status_code == 200
        assert response.content == sample_pdf_bytes

    @patch("server.get_config")
    @patch("server.invoice_generator.generate_invoice")
    def test_plugins_execute_in_order(
        self, mock_generate, mock_get_config, client, sample_config, sample_pdf_bytes
    ):
        """Test that plugins are executed in the correct order"""
        # Setup mocks
        mock_get_config.return_value = sample_config
        mock_generate.return_value = (sample_pdf_bytes, "Invoice_John_Doe_20240131.pdf")

        # Track plugin execution order
        execution_order = []

        def create_plugin_mock(name):
            async def mock_run(*args, **kwargs):
                execution_order.append(name)

            return mock_run

        # Mock plugins with different orders
        sample_config.plugins[0].run = create_plugin_mock("email")
        sample_config.plugins[0].order = 1
        sample_config.plugins[1].run = create_plugin_mock("reimbursement_form")
        sample_config.plugins[1].order = 2

        invoice_data = InvoicePostData(
            startDate=datetime.date(2024, 1, 1),
            endDate=datetime.date(2024, 1, 31),
            currentDate=datetime.date(2024, 1, 31),
            reimbursements=[],
        )

        with patch.object(InvoicePostData, "convert_currency"):
            response = client.post(
                "/generate_invoice", data={"data": invoice_data.model_dump_json()}
            )

        assert response.status_code == 200
        assert execution_order == ["email", "reimbursement_form"]

    @patch("server.get_config")
    @patch("server.invoice_generator.generate_invoice")
    def test_disabled_plugins_not_executed(
        self, mock_generate, mock_get_config, client, sample_config, sample_pdf_bytes
    ):
        """Test that disabled plugins are not executed"""
        # Setup mocks
        mock_get_config.return_value = sample_config
        mock_generate.return_value = (sample_pdf_bytes, "Invoice_John_Doe_20240131.pdf")

        # Disable first plugin
        sample_config.plugins[0].enabled = False
        sample_config.plugins[0].run = AsyncMock()
        sample_config.plugins[1].enabled = True
        sample_config.plugins[1].run = AsyncMock()

        invoice_data = InvoicePostData(
            startDate=datetime.date(2024, 1, 1),
            endDate=datetime.date(2024, 1, 31),
            currentDate=datetime.date(2024, 1, 31),
            reimbursements=[],
        )

        with patch.object(InvoicePostData, "convert_currency"):
            response = client.post(
                "/generate_invoice", data={"data": invoice_data.model_dump_json()}
            )

        assert response.status_code == 200
        # First plugin should not be called, second should be called
        sample_config.plugins[0].run.assert_not_called()
        sample_config.plugins[1].run.assert_called_once()

    def test_invalid_invoice_data(self, client):
        """Test that invalid invoice data returns an error"""
        # Send invalid JSON
        response = client.post("/generate_invoice", data={"data": "invalid json"})

        assert response.status_code == 422  # Unprocessable Entity
