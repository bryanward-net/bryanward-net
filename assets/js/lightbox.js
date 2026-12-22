/* Click an image in a post or page to view it full-screen.
   Click the image (or anywhere) or press Esc to go back.
   Skips images inside links, images in post excerpts on listing pages
   (.post-excerpt), and any image with class "no-zoom". */
(function () {
  'use strict';

  var overlay = null;
  var opener = null;

  function onKey(e) {
    if (e.key === 'Escape' || e.key === 'Esc') {
      e.preventDefault();
      close();
    }
  }

  function close() {
    if (!overlay) return;
    document.removeEventListener('keydown', onKey, true);
    overlay.parentNode.removeChild(overlay);
    overlay = null;
    document.documentElement.classList.remove('lightbox-open');
    if (opener) {
      opener.focus({ preventScroll: true });
      opener = null;
    }
  }

  function open(img) {
    if (overlay) return;
    opener = img;

    var big = document.createElement('img');
    big.src = img.currentSrc || img.src;
    big.alt = img.alt;

    overlay = document.createElement('div');
    overlay.className = 'lightbox';
    overlay.setAttribute('role', 'dialog');
    overlay.setAttribute('aria-modal', 'true');
    overlay.setAttribute('aria-label', img.alt || 'Image');
    overlay.tabIndex = -1;
    overlay.appendChild(big);
    overlay.addEventListener('click', close);

    document.addEventListener('keydown', onKey, true);
    document.body.appendChild(overlay);
    document.documentElement.classList.add('lightbox-open');
    overlay.focus();
  }

  var images = document.querySelectorAll('section img');
  Array.prototype.forEach.call(images, function (img) {
    if (img.closest('a, .post-excerpt') || img.classList.contains('no-zoom')) return;
    img.classList.add('zoomable');
    img.tabIndex = 0;
    img.setAttribute('role', 'button');
    img.addEventListener('click', function () { open(img); });
    img.addEventListener('keydown', function (e) {
      if (e.key === 'Enter' || e.key === ' ') {
        e.preventDefault();
        open(img);
      }
    });
  });
})();
