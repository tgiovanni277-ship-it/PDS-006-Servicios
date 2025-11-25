/**
 * Sistema de Control de Equipos - JavaScript Principal
 * Funcionalidades de interactividad y UX
 */

(function() {
  'use strict';

  // Inicialización cuando el DOM está listo
  document.addEventListener('DOMContentLoaded', function() {
    initAnimations();
    initTooltips();
    initTableEnhancements();
  });

  /**
   * Inicializa animaciones suaves para elementos
   */
  function initAnimations() {
    const cards = document.querySelectorAll('.dashboard-card, .card-soft');
    cards.forEach((card, index) => {
      card.style.opacity = '0';
      card.style.transform = 'translateY(20px)';
      
      setTimeout(() => {
        card.style.transition = 'all 0.5s ease-out';
        card.style.opacity = '1';
        card.style.transform = 'translateY(0)';
      }, index * 100);
    });
  }

  /**
   * Inicializa tooltips de Bootstrap si están disponibles
   */
  function initTooltips() {
    if (typeof bootstrap !== 'undefined') {
      const tooltipTriggerList = [].slice.call(document.querySelectorAll('[data-bs-toggle="tooltip"]'));
      tooltipTriggerList.map(function (tooltipTriggerEl) {
        return new bootstrap.Tooltip(tooltipTriggerEl);
      });
    }
  }

  /**
   * Mejora la experiencia de las tablas
   */
  function initTableEnhancements() {
    const tables = document.querySelectorAll('.table');
    
    tables.forEach(table => {
      // Agregar efecto de hover mejorado
      const rows = table.querySelectorAll('tbody tr');
      rows.forEach(row => {
        row.addEventListener('mouseenter', function() {
          this.style.transition = 'all 0.2s ease';
        });
      });
    });
  }

  /**
   * Función para mostrar notificaciones (si se implementa un sistema de notificaciones)
   */
  function showNotification(message, type = 'info') {
    // Placeholder para futuras notificaciones
    console.log(`[${type.toUpperCase()}] ${message}`);
  }

  /**
   * Función para formatear números con separadores de miles
   */
  function formatNumber(num) {
    return num.toString().replace(/\B(?=(\d{3})+(?!\d))/g, ",");
  }

  // Exportar funciones útiles al scope global si es necesario
  window.AppUtils = {
    showNotification: showNotification,
    formatNumber: formatNumber
  };

})();

