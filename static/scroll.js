// @license magnet:?xt=urn:btih:b8999bbaf509c08d127678643c515b9ab0836bae&dn=ISC.txt ISC
// Loads a feed's next page by itself as the reader scrolls toward it, as
// Pinterest's own pages do: once the reader scrolls, and the "Next page"
// link under a grid of pins is within three screens, it fetches that page
// from the instance and adds its pins below, as a grid of their own (adding
// them to the same grid would move every pin, as its columns rebalance),
// with the link moved on to the page after. Three screens ahead, because
// Pinterest can take about four seconds to answer (measured, logged in).
// Pinterest gets the same requests as from clicking the link, and only when
// the reader scrolls toward it. Pages work without it: the link stays a link.
(function () {
  "use strict";
  if (window.pinataScroll || !("IntersectionObserver" in window) || !window.fetch || !window.DOMParser) {
    return;
  }
  window.pinataScroll = true;

  // The feed is the last grid of pins on the page, with its link right
  // after it. A profile's boards also have a "Next page" link, under a grid
  // of boards: that one stays a link.
  var links = document.querySelectorAll(".pagination");
  var pagination = links.length ? links[links.length - 1] : null;
  if (!pagination || !isGrid(previousElement(pagination)) || !pagination.querySelector("a")) {
    return;
  }
  var link = pagination.querySelector("a");
  var label = link.textContent;
  var busy = false;
  var observer = new IntersectionObserver(function (entries) {
    for (var i = 0; i < entries.length; i++) {
      if (entries[i].isIntersecting) {
        load();
        return;
      }
    }
  }, { rootMargin: "0px 0px 300% 0px" });
  // Only once the reader scrolls: a page looked at without scrolling asks
  // Pinterest for nothing more, however close its link is.
  window.addEventListener("scroll", function () {
    observer.observe(pagination);
  }, { once: true, passive: true });

  function load() {
    if (busy) {
      return;
    }
    busy = true;
    var href = link.href;
    link.textContent = "Loading more pins\u2026";
    fetch(href, { credentials: "same-origin" }).then(function (response) {
      if (!response.ok) {
        throw new Error("HTTP " + response.status);
      }
      return response.text();
    }).then(function (text) {
      var page = new DOMParser().parseFromString(text, "text/html");
      var grids = page.querySelectorAll(".img-container");
      if (!grids.length) {
        throw new Error("no pins");
      }
      // The grid and what follows it, up to its own link: a note such as
      // "Pinterest shows 411 of this board's 460 pins" stays with it.
      var node = grids[grids.length - 1];
      var next = null;
      while (node) {
        if (node.classList && node.classList.contains("pagination")) {
          next = node.querySelector("a");
          break;
        }
        if (node.nodeName === "SCRIPT" || (node.classList && node.classList.contains("footer-note"))) {
          break;
        }
        var after = node.nextSibling;
        pagination.parentNode.insertBefore(document.importNode(node, true), pagination);
        node = after;
      }
      if (!next || next.href === href) {
        observer.disconnect();
        pagination.parentNode.removeChild(pagination);
        return;
      }
      link.href = next.href;
      link.textContent = label;
      busy = false;
      // Observing again checks at once whether the link is still near,
      // as on a short page.
      observer.unobserve(pagination);
      observer.observe(pagination);
    }).catch(function () {
      // Left to the reader: following the link shows what went wrong.
      observer.disconnect();
      link.textContent = label;
    });
  }

  function previousElement(node) {
    do {
      node = node.previousSibling;
    } while (node && node.nodeType !== 1);
    return node;
  }

  function isGrid(node) {
    return !!node && node.classList.contains("img-container");
  }
})();
// @license-end
