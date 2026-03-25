// Toggle custom date inputs visibility based on date_range selection
document.addEventListener('DOMContentLoaded', function() {
    const dateRangeRadios = document.querySelectorAll('input[name="date_range"]');
    const customDateInputs = document.getElementById('custom-date-inputs');

    if (!customDateInputs) return;

    dateRangeRadios.forEach(radio => {
        radio.addEventListener('change', function() {
            if (this.value === 'custom') {
                customDateInputs.style.display = 'block';
            } else {
                customDateInputs.style.display = 'none';
            }
        });
    });
});

// Update file name display in import form
function updateFileName(input) {
    const fileNameSpan = document.getElementById('fileName');
    if (fileNameSpan && input.files && input.files[0]) {
        fileNameSpan.textContent = input.files[0].name;
    }
}
