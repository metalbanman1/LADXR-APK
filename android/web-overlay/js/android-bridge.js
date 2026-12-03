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

    // A small bar at the top of the page showing where generated ROMs are saved.
    function addSaveFolderBar() {
        if (!window.LADXRAndroid.getSaveFolderName || document.getElementById("androidSaveFolder")) return;
        var bar = document.createElement("div");
        bar.id = "androidSaveFolder";
        bar.style.cssText = "font-size: 0.85em; padding: 4px 8px; margin: 0 0 4px 0; background: #eef5ee; border-bottom: 1px solid #cdc; display: flex; gap: 8px; align-items: center; flex-wrap: wrap";
        var text = document.createElement("span");
        var choose = document.createElement("button");
        var clear = document.createElement("button");
        [choose, clear].forEach(function (b) { b.className = "small"; b.style.margin = "0"; });
        choose.onclick = function () { window.LADXRAndroid.chooseSaveFolder(); };
        clear.textContent = "Ask each time";
        clear.onclick = function () { window.LADXRAndroid.clearSaveFolder(); };
        bar.appendChild(text);
        bar.appendChild(choose);
        bar.appendChild(clear);
        document.body.insertBefore(bar, document.body.firstChild);
        window.ladxrRefreshSaveFolder = function () {
            var name = window.LADXRAndroid.getSaveFolderName();
            text.textContent = name ? "Saving ROMs to: " + name : "Saving ROMs: asks each time";
            choose.textContent = name ? "Change folder" : "Choose a folder";
            clear.style.display = name ? "" : "none";
        };
        window.ladxrRefreshSaveFolder();
    }
    if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", addSaveFolderBar);
    } else {
        addSaveFolderBar();
    }

    // Download links that the user taps directly.
    document.addEventListener("click", function (event) {
        var a = event.target && event.target.closest ? event.target.closest("a") : null;
        if (isDownloadLink(a)) {
            event.preventDefault();
            saveUrl(a.href, a.download);
        }
    }, true);
})();
