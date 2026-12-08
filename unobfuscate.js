/* 还原被 Cloudflare Email Address Obfuscation 改写的邮箱
   作用：把 /cdn-cgi/l/email-protection#xxx 和 span.__cf_email__ 还原成可读、
   可点击的 mailto 链接。若后台已关闭混淆，此脚本不做任何事，可安全保留。 */
(function () {
  function decode(hex) {
    var key = parseInt(hex.substr(0, 2), 16);
    var out = '';
    for (var i = 2; i < hex.length; i += 2) {
      out += String.fromCharCode(parseInt(hex.substr(i, 2), 16) ^ key);
    }
    return out;
  }

  function fix() {
    var nodes = document.querySelectorAll(
      'span.__cf_email__[data-cfemail], a[href*="/cdn-cgi/l/email-protection"], a[href*="email-protection#"]'
    );
    Array.prototype.forEach.call(nodes, function (el) {
      var hex = el.getAttribute('data-cfemail');
      if (!hex) {
        var href = el.getAttribute('href') || '';
        var m = href.match(/#([0-9a-fA-F]+)/);
        if (m) hex = m[1];
      }
      if (!hex || hex.length < 4) return;

      var addr = decode(hex).replace(/^mailto:/i, '');
      if (el.tagName === 'A') {
        el.setAttribute('href', 'mailto:' + addr);
        el.textContent = addr;
      } else {
        el.textContent = addr;
      }
      el.classList.remove('__cf_email__');
    });
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', fix);
  } else {
    fix();
  }
})();