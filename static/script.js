// Auto-dismiss alerts after 4 seconds
document.addEventListener('DOMContentLoaded', () => {
  document.querySelectorAll('.alert-dismissible').forEach(alert => {
    setTimeout(() => {
      const bsAlert = bootstrap.Alert.getOrCreateInstance(alert);
      if (bsAlert) bsAlert.close();
    }, 4000);
  });

  // Marks validation: marks <= total_marks
  const marksInput = document.querySelector('input[name="marks"]');
  const totalInput = document.querySelector('input[name="total_marks"]');
  if (marksInput && totalInput) {
    function validateMarks() {
      const m = parseFloat(marksInput.value);
      const t = parseFloat(totalInput.value);
      if (!isNaN(m) && !isNaN(t) && m > t) {
        marksInput.setCustomValidity('Marks cannot exceed total marks.');
        marksInput.classList.add('is-invalid');
      } else {
        marksInput.setCustomValidity('');
        marksInput.classList.remove('is-invalid');
      }
    }
    marksInput.addEventListener('input', validateMarks);
    totalInput.addEventListener('input', validateMarks);
  }

  // Live percentage preview
  if (marksInput && totalInput) {
    const preview = document.createElement('div');
    preview.className = 'form-text text-primary fw-semibold';
    totalInput.parentNode.insertAdjacentElement('afterend', preview);
    function updatePreview() {
      const m = parseFloat(marksInput.value);
      const t = parseFloat(totalInput.value);
      if (!isNaN(m) && !isNaN(t) && t > 0) {
        const pct = ((m / t) * 100).toFixed(1);
        const grade = pct >= 90 ? 'A+' : pct >= 80 ? 'A' : pct >= 70 ? 'B' : pct >= 60 ? 'C' : pct >= 50 ? 'D' : 'F';
        preview.textContent = `Preview: ${pct}% — Grade ${grade}`;
      } else {
        preview.textContent = '';
      }
    }
    marksInput.addEventListener('input', updatePreview);
    totalInput.addEventListener('input', updatePreview);
  }
});
