// Invoice Generator - Alpine.js + HTMX
function invoiceApp() {
  return {
    reimbursements: [],

    init() {
      this.initDatePickers();
      this.setupHTMXHandlers();
      console.log('Invoice generator ready');
    },

    initDatePickers() {
      const now = new Date();
      const firstDay = new Date(now.getFullYear(), now.getMonth(), 1);
      const lastDay = new Date(now.getFullYear(), now.getMonth() + 1, 0);

      flatpickr('#startDate', { dateFormat: 'Y-m-d', defaultDate: firstDay });
      flatpickr('#endDate', { dateFormat: 'Y-m-d', defaultDate: lastDay });
      flatpickr('#currentDate', { dateFormat: 'Y-m-d', defaultDate: now });
    },

    addReimbursement() {
      this.reimbursements.push({ filename: '', filesize: '' });

      // Init date picker for new row after DOM updates
      this.$nextTick(() => {
        const inputs = document.querySelectorAll('.date-input');
        const lastInput = inputs[inputs.length - 1];
        if (lastInput) flatpickr(lastInput, { dateFormat: 'Y-m-d' });
      });
    },

    removeReimbursement(index) {
      this.reimbursements.splice(index, 1);
    },

    showFileName(event, index) {
      const file = event.target.files?.[0];
      if (file) {
        this.reimbursements[index].filename = file.name;
        this.reimbursements[index].filesize = this.formatFileSize(file.size);
      }
    },

    formatFileSize(bytes) {
      if (bytes === 0) return '0 Bytes';
      const k = 1024;
      const sizes = ['Bytes', 'KB', 'MB', 'GB'];
      const i = Math.floor(Math.log(bytes) / Math.log(k));
      return (bytes / Math.pow(k, i)).toFixed(2) + ' ' + sizes[i];
    },

    setupHTMXHandlers() {
      document.body.addEventListener('htmx:afterRequest', (e) => {
        if (e.detail.successful) {
          this.showNotification('Invoice generated successfully!', 'success');
        }
      });

      document.body.addEventListener('htmx:responseError', () => {
        this.showNotification('Failed to generate invoice', 'error');
      });
    },

    showNotification(message, type) {
      const existing = document.querySelector('.notification');
      if (existing) existing.remove();

      const notification = document.createElement('div');
      notification.className = `notification ${type}`;
      notification.innerHTML = `
        <div class="flex items-start">
          <div class="flex-1">
            <p class="font-medium">${type === 'success' ? 'Success' : 'Error'}</p>
            <p class="text-sm">${message}</p>
          </div>
          <button onclick="this.parentElement.parentElement.remove()" class="ml-4 text-2xl leading-none opacity-50 hover:opacity-100">×</button>
        </div>
      `;

      document.body.appendChild(notification);
      setTimeout(() => notification.remove(), 5000);
    },
  };
}
