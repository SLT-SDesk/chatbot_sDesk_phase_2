document.addEventListener("DOMContentLoaded", function () {
    // ===== DOM References =====
    const form = document.getElementById('incident-form');
    const addCategoryBtn = document.getElementById('add-category-btn');
    const addLocationBtn = document.getElementById('add-location-btn');
    const categoryModal = document.getElementById('category-modal');
    const locationModal = document.getElementById('location-modal');
    const closeCategoryModal = document.getElementById('close-category-modal');
    const closeLocationModal = document.getElementById('close-location-modal');
    const categoryList = document.getElementById('category-list');
    const locationList = document.getElementById('location-list');
    const categoryTag = document.getElementById('category-tag');
    const locationTag = document.getElementById('location-tag');
    const fileInput = document.getElementById('attachment');
    const fileNameDisplay = document.getElementById('file-name');

    let selectedCategory = '';
    let selectedLocation = '';

    // ===== Modal Handlers =====
    function openModal(modal) {
        modal.classList.add('active');
    }

    function closeModal(modal) {
        modal.classList.remove('active');
    }

    // Category Modal
    addCategoryBtn.addEventListener('click', () => openModal(categoryModal));
    closeCategoryModal.addEventListener('click', () => closeModal(categoryModal));

    categoryList.addEventListener('click', (e) => {
        if (e.target.tagName === 'LI') {
            selectedCategory = e.target.getAttribute('data-value');
            categoryTag.querySelector('.tag-text').textContent = selectedCategory;
            categoryTag.style.display = 'inline-flex';
            closeModal(categoryModal);
        }
    });

    categoryTag.querySelector('.tag-remove').addEventListener('click', () => {
        selectedCategory = '';
        categoryTag.style.display = 'none';
    });

    // Location Modal
    addLocationBtn.addEventListener('click', () => openModal(locationModal));
    closeLocationModal.addEventListener('click', () => closeModal(locationModal));

    locationList.addEventListener('click', (e) => {
        if (e.target.tagName === 'LI') {
            selectedLocation = e.target.getAttribute('data-value');
            locationTag.querySelector('.tag-text').textContent = selectedLocation;
            locationTag.style.display = 'inline-flex';
            closeModal(locationModal);
        }
    });

    locationTag.querySelector('.tag-remove').addEventListener('click', () => {
        selectedLocation = '';
        locationTag.style.display = 'none';
    });

    // Close modals on overlay click
    [categoryModal, locationModal].forEach(modal => {
        modal.addEventListener('click', (e) => {
            if (e.target === modal) closeModal(modal);
        });
    });

    // Close modals on Escape key
    document.addEventListener('keydown', (e) => {
        if (e.key === 'Escape') {
            closeModal(categoryModal);
            closeModal(locationModal);
        }
    });

    // ===== File Attachment =====
    fileInput.addEventListener('change', () => {
        if (fileInput.files.length > 0) {
            fileNameDisplay.textContent = fileInput.files[0].name;
        } else {
            fileNameDisplay.textContent = '';
        }
    });

    // ===== Form Submission =====
    form.addEventListener('submit', (e) => {
        e.preventDefault();

        const description = document.getElementById('description').value.trim();
        const priority = document.getElementById('priority').value;

        // Validation
        if (!selectedCategory) {
            alert('Please select a Category.');
            return;
        }
        if (!selectedLocation) {
            alert('Please select a Location.');
            return;
        }
        if (!description) {
            alert('Please enter a Description.');
            return;
        }
        if (!priority) {
            alert('Please select a Priority.');
            return;
        }

        const formData = {
            reportedBy: document.getElementById('reporter-id').textContent,
            category: selectedCategory,
            location: selectedLocation,
            description: description,
            priority: priority,
            attachment: fileInput.files.length > 0 ? fileInput.files[0].name : null
        };

        console.log('Incident Submitted:', formData);
        alert('Incident submitted successfully!');

        // Optional: send to server
        // fetch('http://127.0.0.1:5001/api/incident', {
        //     method: 'POST',
        //     headers: { 'Content-Type': 'application/json' },
        //     body: JSON.stringify(formData)
        // })
        // .then(res => res.json())
        // .then(data => console.log('Server response:', data))
        // .catch(err => console.error('Error:', err));
    });
});
