document.addEventListener('DOMContentLoaded', () => {
  // 1. Mobile Navigation Toggle
  const mobileBtn = document.getElementById('mobile-menu-btn');
  const navLinks = document.getElementById('main-nav-links');
  if (mobileBtn && navLinks) {
    mobileBtn.addEventListener('click', () => {
      navLinks.classList.toggle('open');
    });
  }

  // 2. Profile Dropdown Menu
  const profileTrigger = document.getElementById('profile-trigger');
  const profileDropdown = document.getElementById('profile-dropdown');
  if (profileTrigger && profileDropdown) {
    profileTrigger.addEventListener('click', (e) => {
      e.stopPropagation();
      profileDropdown.classList.toggle('open');
    });
    document.addEventListener('click', () => {
      profileDropdown.classList.remove('open');
    });
  }

  // 3. Dismissible Alert Messages
  document.querySelectorAll('.alert-close').forEach((btn) => {
    btn.addEventListener('click', () => {
      const alertEl = btn.closest('.alert');
      if (alertEl) alertEl.remove();
    });
  });

  // 4. AJAX Favourite Toggle (falls back to normal POST if not intercepted)
  function getCsrfToken() {
    const cookie = document.cookie
      .split('; ')
      .find((row) => row.startsWith('csrftoken='));
    return cookie ? decodeURIComponent(cookie.split('=')[1]) : '';
  }

  document.querySelectorAll('.js-fav-form').forEach((form) => {
    form.addEventListener('submit', async (e) => {
      e.preventDefault();
      const btn = form.querySelector('button');
      try {
        const res = await fetch(form.action, {
          method: 'POST',
          headers: {
            'X-Requested-With': 'XMLHttpRequest',
            'X-CSRFToken': getCsrfToken(),
          },
        });
        if (res.redirected) {
          window.location.href = res.url;
          return;
        }
        if (!res.ok) {
          form.submit();
          return;
        }
        const data = await res.json();
        if (btn) {
          btn.classList.toggle('active', data.is_favourited);
          btn.setAttribute(
            'aria-label',
            data.is_favourited ? 'Remove from favourites' : 'Save to favourites'
          );
          const label = btn.querySelector('.js-fav-label');
          if (label) {
            label.textContent = data.is_favourited ? 'Saved' : 'Save';
          }
        }
        const navFavCount = document.getElementById('nav-fav-count');
        if (navFavCount && typeof data.favourites_count === 'number') {
          navFavCount.textContent = data.favourites_count;
        }
      } catch (_err) {
        form.submit();
      }
    });
  });

  // 5. Dynamic Category -> Subcategory Dropdown
  const catSelect = document.querySelector('[data-subcategory-target]');
  if (catSelect) {
    const subSelect = document.getElementById(catSelect.dataset.subcategoryTarget);
    if (subSelect) {
      catSelect.addEventListener('change', async () => {
        const catId = catSelect.value;
        const currentVal = subSelect.value;
        subSelect.innerHTML = '<option value="">---------</option>';
        if (!catId) return;
        try {
          const res = await fetch(`/api/subcategories/?category_id=${encodeURIComponent(catId)}`);
          if (!res.ok) return;
          const data = await res.json();
          data.subcategories.forEach((sub) => {
            const opt = document.createElement('option');
            opt.value = sub.id;
            opt.textContent = sub.group_label ? `${sub.group_label}: ${sub.name}` : sub.name;
            if (String(sub.id) === String(currentVal)) opt.selected = true;
            subSelect.appendChild(opt);
          });
        } catch (_err) {
          // Silently keep basic options
        }
      });
    }
  }

  // 6. Browser Geolocation Permission Handler for Nearby Search
  const geoBtn = document.getElementById('use-geolocation-btn');
  if (geoBtn) {
    const geoStatus = document.getElementById('geolocation-status');
    geoBtn.addEventListener('click', () => {
      if (!navigator.geolocation) {
        if (geoStatus) geoStatus.textContent = 'Browser geolocation is not supported. Use city or PIN code filters.';
        return;
      }
      if (geoStatus) geoStatus.textContent = 'Requesting location permission...';
      navigator.geolocation.getCurrentPosition(
        (pos) => {
          const latInput = document.getElementById('filter-lat');
          const lngInput = document.getElementById('filter-lng');
          const sortSelect = document.getElementById('filter-sort');
          if (latInput && lngInput) {
            latInput.value = pos.coords.latitude.toFixed(6);
            lngInput.value = pos.coords.longitude.toFixed(6);
            if (sortSelect) sortSelect.value = 'nearest';
            if (geoStatus) geoStatus.textContent = 'Location detected! Updating nearby rentals...';
            const form = geoBtn.closest('form');
            if (form) form.submit();
          }
        },
        () => {
          if (geoStatus) {
            geoStatus.textContent = 'Location permission denied. You can still search by State, City, or PIN code.';
          }
        },
        { timeout: 8000 }
      );
    });
  }

  // 7. Location Preset Quick Fill (State/District/City/Locality/PIN)
  const locDataEl = document.getElementById('location-hierarchy-data');
  if (locDataEl) {
    let locTree = {};
    try {
      locTree = JSON.parse(locDataEl.textContent);
    } catch (_e) {
      locTree = {};
    }
    const stateSel = document.getElementById('preset-state');
    const citySel = document.getElementById('preset-city');
    const locSel = document.getElementById('preset-locality');
    if (stateSel && citySel && locSel) {
      Object.keys(locTree).sort().forEach((st) => {
        const opt = document.createElement('option');
        opt.value = st;
        opt.textContent = st;
        stateSel.appendChild(opt);
      });

      stateSel.addEventListener('change', () => {
        const st = stateSel.value;
        citySel.innerHTML = '<option value="">Select city...</option>';
        locSel.innerHTML = '<option value="">Select locality...</option>';
        if (!st || !locTree[st]) return;
        Object.entries(locTree[st]).forEach(([district, cities]) => {
          Object.keys(cities).forEach((ct) => {
            const opt = document.createElement('option');
            opt.value = `${district}::${ct}`;
            opt.textContent = `${ct} (${district})`;
            citySel.appendChild(opt);
          });
        });
      });

      citySel.addEventListener('change', () => {
        const st = stateSel.value;
        const val = citySel.value;
        locSel.innerHTML = '<option value="">Select locality...</option>';
        if (!st || !val) return;
        const [district, ct] = val.split('::');
        const cityInfo = locTree[st]?.[district]?.[ct];
        if (!cityInfo) return;
        cityInfo.localities.forEach(([lName, pin, lat, lng]) => {
          const opt = document.createElement('option');
          opt.value = JSON.stringify({ st, district, ct, lName, pin, lat, lng });
          opt.textContent = `${lName} (${pin})`;
          locSel.appendChild(opt);
        });
      });

      locSel.addEventListener('change', () => {
        if (!locSel.value) return;
        try {
          const picked = JSON.parse(locSel.value);
          const setField = (selector, v) => {
            const el = document.querySelector(selector);
            if (el) el.value = v;
          };
          setField('[name$="state"]', picked.st);
          setField('[name$="district"]', picked.district);
          setField('[name$="city"]', picked.ct);
          setField('[name$="locality"]', picked.lName);
          setField('[name$="pin_code"]', picked.pin);
          setField('[name$="latitude"]', picked.lat);
          setField('[name$="longitude"]', picked.lng);
        } catch (_e) {
          // ignore
        }
      });
    }
  }

  // 8. Equipment Detail Image Switcher
  const mainImg = document.getElementById('detail-main-image');
  document.querySelectorAll('.gallery-thumb').forEach((thumb) => {
    thumb.addEventListener('click', () => {
      if (mainImg && thumb.dataset.fullSrc) {
        mainImg.src = thumb.dataset.fullSrc;
      }
      document.querySelectorAll('.gallery-thumb').forEach((t) => t.classList.remove('active'));
      thumb.classList.add('active');
    });
  });

  // 9. Live Rental Cost & Availability Estimator
  const estimatorEl = document.getElementById('rental-estimator');
  if (estimatorEl) {
    const eqId = estimatorEl.dataset.equipmentId;
    const startInput = estimatorEl.querySelector('[name="start_date"]');
    const endInput = estimatorEl.querySelector('[name="end_date"]');
    const qtyInput = estimatorEl.querySelector('[name="quantity"]');
    const outputBox = document.getElementById('estimator-output');
    const submitBtn = document.getElementById('booking-submit-btn');

    async function updateEstimate() {
      if (!startInput?.value || !endInput?.value || !outputBox) return;
      const qty = qtyInput ? qtyInput.value || '1' : '1';
      try {
        const url = `/rentals/api/estimate/?equipment_id=${encodeURIComponent(eqId)}&start_date=${encodeURIComponent(startInput.value)}&end_date=${encodeURIComponent(endInput.value)}&quantity=${encodeURIComponent(qty)}`;
        const res = await fetch(url);
        const data = await res.json();
        if (!data.ok) {
          outputBox.innerHTML = `<span style="color:var(--danger);font-weight:600;">${data.error}</span>`;
          if (submitBtn) submitBtn.disabled = true;
          return;
        }
        let warn = '';
        if (data.min_days_error) {
          warn = `<div style="color:var(--danger);font-weight:600;margin-top:0.35rem;">${data.min_days_error}</div>`;
        } else if (!data.is_available) {
          warn = `<div style="color:var(--danger);font-weight:600;margin-top:0.35rem;">Only ${data.available_units} unit(s) available for these dates.</div>`;
        }
        outputBox.innerHTML = `
          <div><strong>Duration:</strong> ${data.pricing_summary}</div>
          <div><strong>Rental Cost:</strong> ₹${data.rental_subtotal}</div>
          <div><strong>Refundable Security Deposit:</strong> ₹${data.security_deposit}</div>
          <div style="margin-top:0.35rem;font-size:1rem;"><strong>Total Payable on Pickup: ₹${data.total_payable_on_pickup}</strong></div>
          <div style="font-size:0.8rem;color:var(--text-muted);">Available for selected dates: ${data.available_units} unit(s)</div>
          ${warn}
        `;
        if (submitBtn) submitBtn.disabled = !data.is_available;
      } catch (_err) {
        // Ignore network errors
      }
    }

    [startInput, endInput, qtyInput].forEach((el) => {
      if (el) el.addEventListener('change', updateEstimate);
    });
    if (startInput?.value && endInput?.value) {
      updateEstimate();
    }
  }

  // 10. Registration Role Toggle
  const roleRadios = document.querySelectorAll('input[name="role"]');
  const ownerSection = document.getElementById('register-owner-fields');
  const studentSection = document.getElementById('register-student-fields');
  function syncRoleFields() {
    const selected = document.querySelector('input[name="role"]:checked');
    if (!selected) return;
    document.querySelectorAll('.role-choice-card').forEach((card) => {
      card.classList.toggle('selected', card.dataset.role === selected.value);
    });
    if (ownerSection) ownerSection.style.display = selected.value === 'owner' ? 'block' : 'none';
    if (studentSection) studentSection.style.display = selected.value === 'student' ? 'block' : 'none';
  }
  if (roleRadios.length > 0) {
    roleRadios.forEach((r) => r.addEventListener('change', syncRoleFields));
    syncRoleFields();
  }
});
