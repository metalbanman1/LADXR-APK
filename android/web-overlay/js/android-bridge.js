"use strict";
// Injected into every page of the Android build by prepare_assets.py.
// WebView cannot handle <a download> links, so hand downloads to the native app instead.
(function () {
    if (!window.LADXRAndroid) return;

    function toBase64(buffer) {
        var bytes = new Uint8Array(buffer);
        var chunks = [];
        for (var i = 0; i < bytes.length; i += 0x8000) {
            chunks.push(String.fromCharCode.apply(null, bytes.subarray(i, i + 0x8000)));
        }
        return btoa(chunks.join(""));
    }

    async function saveUrl(url, filename) {
        try {
            var response = await fetch(url);
            var blob = await response.blob();
            var buffer = await blob.arrayBuffer();
            window.LADXRAndroid.saveFile(filename || "download", toBase64(buffer), blob.type || "application/octet-stream");
        } catch (e) {
            alert("Saving " + filename + " failed: " + e);
        }
    }

    function isDownloadLink(a) {
        return a && a.hasAttribute("download") && /^(blob|data):/i.test(a.href);
    }

    var originalClick = HTMLAnchorElement.prototype.click;
    HTMLAnchorElement.prototype.click = function () {
        if (isDownloadLink(this)) {
            saveUrl(this.href, this.download);
            return;
        }
        return originalClick.call(this);
    };

    // Download links that the user taps directly.
    document.addEventListener("click", function (event) {
        var a = event.target && event.target.closest ? event.target.closest("a") : null;
        if (isDownloadLink(a)) {
            event.preventDefault();
            saveUrl(a.href, a.download);
        }
    }, true);
})();
