// Invoice Generator - Alpine.js + HTMX
function invoiceApp() {
  return {
    reimbursements: [],

    init() {
      this.initDatePickers();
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

    // /generate_invoice takes one JSON field `data` plus the receipt files, and answers with the PDF.
    // A plain form post sends each field on its own (422), so build the request here.
    buildRequest(form) {
      const body = new FormData();
      const data = {};
      const reimbursements = {};

      for (const [key, value] of new FormData(form).entries()) {
        const match = key.match(/^reimbursement_(\d+)_(\w+)$/);
        if (match) {
          const [, index, field] = match;
          reimbursements[index] ??= {};
          if (value instanceof File) {
            if (value.name) body.append('files', value);
            reimbursements[index].filename = value.name;
          } else {
            reimbursements[index][field] = value;
          }
        } else if (typeof value === 'string' && value.trim() !== '') {
          data[key] = value.trim();
        }
      }

      const rows = Object.values(reimbursements);
      if (rows.length > 0) data.reimbursements = rows;
      body.append('data', JSON.stringify(data));
      return body;
    },

    async submit(form) {
      const overlay = document.getElementById('loadingOverlay');
      overlay.classList.remove('hidden');
      try {
        const response = await fetch('/generate_invoice', { method: 'POST', body: this.buildRequest(form) });
        if (!response.ok) {
          this.showNotification(`Failed to generate invoice (${response.status}): ${await this.errorText(response)}`, 'error');
          return;
        }
        const disposition = response.headers.get('content-disposition') || '';
        const filename = (disposition.match(/filename="?([^";]+)"?/) || [])[1] || 'invoice.pdf';
        this.download(await response.blob(), filename);
        this.showNotification('Invoice generated successfully!', 'success');
      } catch (error) {
        this.showNotification('Network error. Please try again.', 'error');
      } finally {
        overlay.classList.add('hidden');
      }
    },

    async errorText(response) {
      try {
        const body = await response.json();
        if (Array.isArray(body.detail)) return body.detail.map((d) => `${(d.loc || []).join('.')}: ${d.msg}`).join('; ');
        return body.detail || response.statusText;
      } catch {
        return response.statusText;
      }
    },

    download(blob, filename) {
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = filename;
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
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
