/**
 * MARKETPLACE - Main JavaScript
 * Fonctionnalités principales de l'application
 */

// ============================================
// 1. INITIALISATION
// ============================================

document.addEventListener('DOMContentLoaded', function() {
    console.log('✅ Marketplace JS loaded');

    // Initialiser les fonctionnalités
    initFavorites();
    initSearch();
    initImagePreview();
    initTooltips();
    initConfirmDialogs();
});

// ============================================
// 2. GESTION DES FAVORIS
// ============================================

function initFavorites() {
    const favoriteBtns = document.querySelectorAll('.favorite-btn');

    favoriteBtns.forEach(btn => {
        btn.addEventListener('click', function(e) {
            e.preventDefault();
            e.stopPropagation();

            const productId = this.dataset.productId;
            const icon = this.querySelector('i');

            // Toggle favoris via AJAX
            toggleFavorite(productId, icon);
        });
    });
}

function toggleFavorite(productId, icon) {
    // Vérifier si l'utilisateur est connecté
    if (!isAuthenticated()) {
        showLoginModal();
        return;
    }

    // Appel AJAX
    fetch(`/api/favorites/toggle/${productId}`, {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
            'X-Requested-With': 'XMLHttpRequest'
        }
    })
    .then(response => response.json())
    .then(data => {
        if (data.success) {
            // Toggle l'icône
            if (data.is_favorite) {
                icon.classList.remove('far');
                icon.classList.add('fas');
                icon.style.color = 'red';
                showToast('Ajouté aux favoris', 'success');
            } else {
                icon.classList.remove('fas');
                icon.classList.add('far');
                icon.style.color = '';
                showToast('Retiré des favoris', 'info');
            }
        }
    })
    .catch(error => {
        console.error('Erreur:', error);
        showToast('Une erreur est survenue', 'danger');
    });
}

// ============================================
// 3. RECHERCHE AVEC AUTOCOMPLÉTION
// ============================================

function initSearch() {
    const searchInput = document.querySelector('input[name="q"]');

    if (!searchInput) return;

    let debounceTimer;

    searchInput.addEventListener('input', function() {
        clearTimeout(debounceTimer);

        const query = this.value.trim();

        if (query.length < 2) {
            hideSuggestions();
            return;
        }

        // Debounce: attendre 300ms après la dernière frappe
        debounceTimer = setTimeout(() => {
            fetchSuggestions(query);
        }, 300);
    });
}

function fetchSuggestions(query) {
    fetch(`/api/search/suggestions?q=${encodeURIComponent(query)}`)
        .then(response => response.json())
        .then(data => {
            if (data.suggestions && data.suggestions.length > 0) {
                showSuggestions(data.suggestions);
            } else {
                hideSuggestions();
            }
        })
        .catch(error => {
            console.error('Erreur suggestions:', error);
        });
}

function showSuggestions(suggestions) {
    // Créer ou récupérer le conteneur de suggestions
    let container = document.getElementById('search-suggestions');

    if (!container) {
        container = document.createElement('div');
        container.id = 'search-suggestions';
        container.className = 'list-group position-absolute w-100 shadow-lg';
        container.style.zIndex = '1000';

        const searchForm = document.querySelector('form input[name="q"]').parentElement;
        searchForm.style.position = 'relative';
        searchForm.appendChild(container);
    }

    // Remplir les suggestions
    container.innerHTML = suggestions.map(suggestion => `
        <a href="/products?q=${encodeURIComponent(suggestion)}"
           class="list-group-item list-group-item-action">
            <i class="fas fa-search me-2 text-muted"></i>${suggestion}
        </a>
    `).join('');
}

function hideSuggestions() {
    const container = document.getElementById('search-suggestions');
    if (container) {
        container.remove();
    }
}

// ============================================
// 4. PRÉVISUALISATION D'IMAGES
// ============================================

function initImagePreview() {
    const imageInputs = document.querySelectorAll('input[type="file"][accept*="image"]');

    imageInputs.forEach(input => {
        input.addEventListener('change', function(e) {
            const file = e.target.files[0];

            if (file && file.type.startsWith('image/')) {
                const reader = new FileReader();

                reader.onload = function(e) {
                    // Trouver ou créer l'élément de prévisualisation
                    let preview = document.getElementById('image-preview');

                    if (!preview) {
                        preview = document.createElement('div');
                        preview.id = 'image-preview';
                        preview.className = 'mt-3';
                        input.parentElement.appendChild(preview);
                    }

                    preview.innerHTML = `
                        <img src="${e.target.result}"
                             class="img-thumbnail"
                             style="max-width: 200px; max-height: 200px;">
                        <p class="text-muted small mt-2">
                            <i class="fas fa-check-circle text-success me-1"></i>
                            ${file.name} (${formatFileSize(file.size)})
                        </p>
                    `;
                };

                reader.readAsDataURL(file);
            }
        });
    });
}

function formatFileSize(bytes) {
    if (bytes < 1024) return bytes + ' B';
    if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + ' KB';
    return (bytes / (1024 * 1024)).toFixed(1) + ' MB';
}

// ============================================
// 5. TOOLTIPS BOOTSTRAP
// ============================================

function initTooltips() {
    const tooltipTriggerList = [].slice.call(
        document.querySelectorAll('[data-bs-toggle="tooltip"]')
    );

    tooltipTriggerList.map(function (tooltipTriggerEl) {
        return new bootstrap.Tooltip(tooltipTriggerEl);
    });
}

// ============================================
// 6. DIALOGUES DE CONFIRMATION
// ============================================

function initConfirmDialogs() {
    const confirmBtns = document.querySelectorAll('[data-confirm]');

    confirmBtns.forEach(btn => {
        btn.addEventListener('click', function(e) {
            const message = this.dataset.confirm || 'Êtes-vous sûr ?';

            if (!confirm(message)) {
                e.preventDefault();
                return false;
            }
        });
    });
}

// ============================================
// 7. TOAST NOTIFICATIONS
// ============================================

function showToast(message, type = 'info') {
    // Créer le conteneur de toasts s'il n'existe pas
    let toastContainer = document.getElementById('toast-container');

    if (!toastContainer) {
        toastContainer = document.createElement('div');
        toastContainer.id = 'toast-container';
        toastContainer.className = 'position-fixed bottom-0 end-0 p-3';
        toastContainer.style.zIndex = '9999';
        document.body.appendChild(toastContainer);
    }

    // Créer le toast
    const toastId = 'toast-' + Date.now();
    const toastHTML = `
        <div id="${toastId}" class="toast align-items-center text-white bg-${type} border-0" role="alert">
            <div class="d-flex">
                <div class="toast-body">
                    <i class="fas fa-info-circle me-2"></i>${message}
                </div>
                <button type="button" class="btn-close btn-close-white me-2 m-auto"
                        data-bs-dismiss="toast"></button>
            </div>
        </div>
    `;

    toastContainer.insertAdjacentHTML('beforeend', toastHTML);

    // Initialiser et afficher le toast
    const toastElement = document.getElementById(toastId);
    const toast = new bootstrap.Toast(toastElement, { delay: 3000 });
    toast.show();

    // Supprimer après fermeture
    toastElement.addEventListener('hidden.bs.toast', function() {
        this.remove();
    });
}

// ============================================
// 8. UTILITAIRES
// ============================================

function isAuthenticated() {
    // Vérifier si l'utilisateur est connecté
    // Cette info peut être dans une meta tag ou variable globale
    return document.querySelector('meta[name="user-authenticated"]')?.content === 'true' ||
           document.querySelector('.navbar .dropdown-toggle')?.textContent.trim().length > 0;
}

function showLoginModal() {
    // Afficher une modale invitant à se connecter
    if (confirm('Vous devez être connecté pour cette action. Voulez-vous vous connecter ?')) {
        window.location.href = '/auth/login?next=' + encodeURIComponent(window.location.pathname);
    }
}

function formatCurrency(amount) {
    return new Intl.NumberFormat('fr-DJ', {
        style: 'currency',
        currency: 'DJF',
        minimumFractionDigits: 0
    }).format(amount);
}

// ============================================
// 9. LOADING OVERLAY
// ============================================

function showLoading() {
    const overlay = document.createElement('div');
    overlay.id = 'loading-overlay';
    overlay.className = 'spinner-overlay';
    overlay.innerHTML = '<div class="spinner"></div>';
    document.body.appendChild(overlay);
}

function hideLoading() {
    const overlay = document.getElementById('loading-overlay');
    if (overlay) {
        overlay.remove();
    }
}

// ============================================
// 10. COPIER DANS LE PRESSE-PAPIER
// ============================================

function copyToClipboard(text) {
    navigator.clipboard.writeText(text).then(() => {
        showToast('Copié dans le presse-papiers', 'success');
    }).catch(err => {
        console.error('Erreur copie:', err);
        showToast('Erreur lors de la copie', 'danger');
    });
}

// ============================================
// 11. VALIDATION DE FORMULAIRE
// ============================================

function validateForm(formId) {
    const form = document.getElementById(formId);

    if (!form) return false;

    // Bootstrap validation classes
    if (!form.checkValidity()) {
        form.classList.add('was-validated');
        return false;
    }

    return true;
}

// ============================================
// 12. EXPORTS GLOBAUX
// ============================================

// Rendre certaines fonctions accessibles globalement
window.showToast = showToast;
window.showLoading = showLoading;
window.hideLoading = hideLoading;
window.copyToClipboard = copyToClipboard;
window.validateForm = validateForm;