// ============================================
// CONFIGURATION & STATE
// ============================================
let reimbursementIndex = 0;
let flatpickrInstances = {
    startDate: null,
    endDate: null,
    currentDate: null
};

// ============================================
// INITIALIZATION
// ============================================
document.addEventListener('DOMContentLoaded', function() {
    initializeDatePickers();
    initializeEventListeners();
});

// ============================================
// DATE PICKER INITIALIZATION
// ============================================
function initializeDatePickers() {
    const now = new Date();

    // First day of current month
    const firstDay = new Date(now.getFullYear(), now.getMonth(), 1);

    // Last day of current month
    const lastDay = new Date(now.getFullYear(), now.getMonth() + 1, 0);

    flatpickrInstances.startDate = flatpickr("#startDate", {
        dateFormat: "Y-m-d",
        defaultDate: firstDay,
        onChange: function(selectedDates) {
            validateDates();
        }
    });

    flatpickrInstances.endDate = flatpickr("#endDate", {
        dateFormat: "Y-m-d",
        defaultDate: lastDay,
        onChange: function(selectedDates) {
            validateDates();
        }
    });

    flatpickrInstances.currentDate = flatpickr("#currentDate", {
        dateFormat: "Y-m-d",
        defaultDate: now
    });
}

// ============================================
// EVENT LISTENERS
// ============================================
function initializeEventListeners() {
    document.getElementById('invoiceForm').addEventListener('submit', handleFormSubmit);
    document.getElementById('addReimbursementBtn').addEventListener('click', addReimbursement);
}

// ============================================
// FORM VALIDATION
// ============================================
function validateDates() {
    const startDate = document.getElementById('startDate').value;
    const endDate = document.getElementById('endDate').value;
    const startDateError = document.getElementById('startDateError');
    const endDateError = document.getElementById('endDateError');

    // Clear previous errors
    startDateError.textContent = '';
    endDateError.textContent = '';
    document.getElementById('startDate').classList.remove('input-error');
    document.getElementById('endDate').classList.remove('input-error');

    if (startDate && endDate) {
        const start = new Date(startDate);
        const end = new Date(endDate);

        // Check if dates are in the same month
        if (start.getMonth() !== end.getMonth() || start.getFullYear() !== end.getFullYear()) {
            const errorMsg = 'Start and end dates must be in the same month';
            startDateError.textContent = errorMsg;
            endDateError.textContent = errorMsg;
            document.getElementById('startDate').classList.add('input-error');
            document.getElementById('endDate').classList.add('input-error');
            return false;
        }

        // Check if start date is before end date
        if (start > end) {
            endDateError.textContent = 'End date must be after start date';
            document.getElementById('endDate').classList.add('input-error');
            return false;
        }
    }

    return true;
}

function validateForm() {
    let isValid = true;

    // Validate dates
    if (!validateDates()) {
        isValid = false;
    }

    // You can add more validation here as needed

    return isValid;
}

// ============================================
// REIMBURSEMENT MANAGEMENT
// ============================================
function addReimbursement() {
    const container = document.getElementById('reimbursementsContainer');
    const reasonContainer = document.getElementById('reimbursementsReasonContainer');

    // Show reason field when first reimbursement is added
    if (container.children.length === 0) {
        reasonContainer.classList.remove('hidden');
    }

    const reimbursementCard = document.createElement('div');
    reimbursementCard.className = 'border border-gray-200 rounded-lg p-6 bg-gray-50';
    reimbursementCard.innerHTML = `
        <div class="flex justify-between items-center mb-4">
            <h3 class="text-sm font-medium text-gray-900">Reimbursement #${reimbursementIndex + 1}</h3>
            <button
                type="button"
                class="remove-reimbursement text-red-600 hover:text-red-800 text-sm font-medium"
                onclick="removeReimbursement(this)"
            >
                Remove
            </button>
        </div>

        <div class="grid grid-cols-1 md:grid-cols-2 gap-4 mb-4">
            <div>
                <label class="block text-sm font-medium text-gray-700 mb-2">Name</label>
                <input
                    type="text"
                    name="reimbursement_${reimbursementIndex}_name"
                    class="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
                    placeholder="Description"
                    required
                >
            </div>
            <div>
                <label class="block text-sm font-medium text-gray-700 mb-2">Amount</label>
                <input
                    type="number"
                    step="0.01"
                    name="reimbursement_${reimbursementIndex}_amount"
                    class="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
                    placeholder="0.00"
                    required
                >
            </div>
            <div>
                <label class="block text-sm font-medium text-gray-700 mb-2">Currency</label>
                <input
                    type="text"
                    name="reimbursement_${reimbursementIndex}_currency"
                    class="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
                    placeholder="EUR"
                    required
                >
            </div>
            <div>
                <label class="block text-sm font-medium text-gray-700 mb-2">Date</label>
                <input
                    type="text"
                    name="reimbursement_${reimbursementIndex}_date"
                    class="reimbursement-date w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
                    placeholder="Select date"
                    required
                >
            </div>
        </div>

        <div>
            <label class="block text-sm font-medium text-gray-700 mb-2">Receipt</label>
            <div class="drag-drop-zone rounded-lg p-6 text-center" data-index="${reimbursementIndex}">
                <svg class="mx-auto h-12 w-12 text-gray-400" stroke="currentColor" fill="none" viewBox="0 0 48 48">
                    <path d="M28 8H12a4 4 0 00-4 4v20m32-12v8m0 0v8a4 4 0 01-4 4H12a4 4 0 01-4-4v-4m32-4l-3.172-3.172a4 4 0 00-5.656 0L28 28M8 32l9.172-9.172a4 4 0 015.656 0L28 28m0 0l4 4m4-24h8m-4-4v8m-12 4h.02" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" />
                </svg>
                <p class="mt-2 text-sm text-gray-600">
                    <span class="font-medium text-blue-600 hover:text-blue-500">Click to upload</span> or drag and drop
                </p>
                <p class="text-xs text-gray-500">PDF, PNG, JPG up to 10MB</p>
                <input
                    type="file"
                    name="reimbursement_${reimbursementIndex}_receipt"
                    class="hidden file-input"
                    accept="image/*,.pdf"
                >
            </div>
            <div class="file-preview hidden"></div>
        </div>
    `;

    container.appendChild(reimbursementCard);

    // Initialize date picker for this reimbursement
    const dateInput = reimbursementCard.querySelector('.reimbursement-date');
    flatpickr(dateInput, {
        dateFormat: "Y-m-d"
    });

    // Initialize drag and drop for this reimbursement
    initializeDragDrop(reimbursementCard.querySelector('.drag-drop-zone'));

    reimbursementIndex++;
}

function removeReimbursement(button) {
    const card = button.closest('.border');
    card.remove();

    // Hide reason field if no reimbursements left
    const container = document.getElementById('reimbursementsContainer');
    const reasonContainer = document.getElementById('reimbursementsReasonContainer');
    if (container.children.length === 0) {
        reasonContainer.classList.add('hidden');
    }

    // Renumber remaining reimbursements
    Array.from(container.children).forEach((card, index) => {
        card.querySelector('h3').textContent = `Reimbursement #${index + 1}`;
    });
}

// ============================================
// DRAG & DROP FILE UPLOAD
// ============================================
function initializeDragDrop(dropZone) {
    const fileInput = dropZone.querySelector('.file-input');
    const filePreview = dropZone.parentElement.querySelector('.file-preview');

    // Click to upload
    dropZone.addEventListener('click', () => fileInput.click());

    // Drag and drop events
    ['dragenter', 'dragover', 'dragleave', 'drop'].forEach(eventName => {
        dropZone.addEventListener(eventName, preventDefaults, false);
    });

    function preventDefaults(e) {
        e.preventDefault();
        e.stopPropagation();
    }

    ['dragenter', 'dragover'].forEach(eventName => {
        dropZone.addEventListener(eventName, () => {
            dropZone.classList.add('dragover');
        }, false);
    });

    ['dragleave', 'drop'].forEach(eventName => {
        dropZone.addEventListener(eventName, () => {
            dropZone.classList.remove('dragover');
        }, false);
    });

    dropZone.addEventListener('drop', function(e) {
        const dt = e.dataTransfer;
        const files = dt.files;
        fileInput.files = files;
        handleFileSelect(files[0], filePreview);
    });

    fileInput.addEventListener('change', function(e) {
        if (this.files.length > 0) {
            handleFileSelect(this.files[0], filePreview);
        }
    });
}

function handleFileSelect(file, previewElement) {
    if (file) {
        previewElement.classList.remove('hidden');
        previewElement.innerHTML = `
            <div class="flex items-center justify-between">
                <div class="flex items-center">
                    <svg class="h-5 w-5 text-gray-400 mr-2" fill="currentColor" viewBox="0 0 20 20">
                        <path fill-rule="evenodd" d="M8 4a3 3 0 00-3 3v4a5 5 0 0010 0V7a1 1 0 112 0v4a7 7 0 11-14 0V7a5 5 0 0110 0v4a3 3 0 11-6 0V7a1 1 0 012 0v4a1 1 0 102 0V7a3 3 0 00-3-3z" clip-rule="evenodd" />
                    </svg>
                    <span class="text-sm text-gray-700">${file.name}</span>
                </div>
                <span class="text-xs text-gray-500">${formatFileSize(file.size)}</span>
            </div>
        `;
    }
}

function formatFileSize(bytes) {
    if (bytes === 0) return '0 Bytes';
    const k = 1024;
    const sizes = ['Bytes', 'KB', 'MB', 'GB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return Math.round(bytes / Math.pow(k, i) * 100) / 100 + ' ' + sizes[i];
}

// ============================================
// FORM SUBMISSION
// ============================================
function handleFormSubmit(e) {
    e.preventDefault();

    if (!validateForm()) {
        showNotification('Please fix the errors before submitting', 'error');
        return;
    }

    const formData = new FormData();
    const data = {};
    const reimbursements = {};

    const form = document.getElementById('invoiceForm');
    const rawFormData = new FormData(form);

    for (const [key, value] of rawFormData.entries()) {
        if (key.startsWith('reimbursement_')) {
            const parts = key.split('_');
            const index = parts[1];
            const fieldName = parts[2];

            if (!reimbursements[index]) {
                reimbursements[index] = {};
            }

            if (value instanceof File) {
                formData.append('files', value);
                reimbursements[index]['filename'] = value.name;
            } else {
                reimbursements[index][fieldName] = value;
            }
        } else if (value.trim() !== '') {
            data[key] = value;
        }
    }

    if (Object.keys(reimbursements).length > 0) {
        data['reimbursements'] = Object.values(reimbursements);
    }

    formData.append('data', JSON.stringify(data));

    // Show loading overlay
    showLoading(true);

    // Send request
    axios.post('generate_invoice', formData, {
        responseType: 'arraybuffer',
        timeout: 30000
    })
    .then(function(response) {
        hideLoading();

        // Download PDF
        const contentDisposition = response.headers['content-disposition'];
        const filename = contentDisposition.split(';')[1].trim().split('=')[1].replace(/"/g, '');
        const blob = new Blob([response.data], { type: 'application/pdf' });
        const url = window.URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = filename;
        document.body.appendChild(a);
        a.click();
        window.URL.revokeObjectURL(url);
        document.body.removeChild(a);

        showNotification('Invoice generated successfully!', 'success');
    })
    .catch(function(error) {
        hideLoading();
        const errorMessage = error.response
            ? `Failed with status ${error.response.status}`
            : 'Network error. Please try again.';
        showNotification(errorMessage, 'error');
    });
}

// ============================================
// UI HELPERS
// ============================================
function showLoading(show) {
    const overlay = document.getElementById('loadingOverlay');
    if (show) {
        overlay.classList.remove('hidden');
    } else {
        overlay.classList.add('hidden');
    }
}

function hideLoading() {
    showLoading(false);
}

function showNotification(message, type = 'success') {
    // Remove any existing notifications
    const existing = document.querySelector('.notification');
    if (existing) {
        existing.remove();
    }

    const notification = document.createElement('div');
    notification.className = `notification ${type}`;
    notification.innerHTML = `
        <div class="flex items-start">
            <div class="flex-1">
                <p class="font-medium">${type === 'success' ? 'Success' : 'Error'}</p>
                <p class="text-sm mt-1">${message}</p>
            </div>
            <button onclick="this.parentElement.parentElement.remove()" class="ml-4 text-gray-400 hover:text-gray-600">
                <svg class="h-5 w-5" fill="currentColor" viewBox="0 0 20 20">
                    <path fill-rule="evenodd" d="M4.293 4.293a1 1 0 011.414 0L10 8.586l4.293-4.293a1 1 0 111.414 1.414L11.414 10l4.293 4.293a1 1 0 01-1.414 1.414L10 11.414l-4.293 4.293a1 1 0 01-1.414-1.414L8.586 10 4.293 5.707a1 1 0 010-1.414z" clip-rule="evenodd" />
                </svg>
            </button>
        </div>
    `;

    document.body.appendChild(notification);

    // Auto-remove after 5 seconds
    setTimeout(() => {
        if (notification.parentElement) {
            notification.style.animation = 'slideOut 0.3s ease';
            setTimeout(() => notification.remove(), 300);
        }
    }, 5000);
}
