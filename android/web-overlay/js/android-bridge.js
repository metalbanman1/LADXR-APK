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

    // File inputs: the app opens the file picker, reads the file and hands its bytes back through
    // ladxrReceiveFile, which puts the file in the input as if it had been picked normally.
    function pickWithApp(input) {
        if (!window.LADXRAndroid.pickFile || !input || input.type !== "file" || !input.id) return false;
        window.LADXRAndroid.pickFile(input.id);
        return true;
    }
    var originalInputClick = HTMLInputElement.prototype.click;
    HTMLInputElement.prototype.click = function () {
        if (pickWithApp(this)) return;
        return originalInputClick.call(this);
    };
    document.addEventListener("click", function (event) {
        var target = event.target;
        if (!target || !target.closest) return;
        var input = null;
        if (target.matches && target.matches("input[type=file]")) {
            input = target;
        } else {
            var label = target.closest("label[for]");
            if (label) input = document.getElementById(label.htmlFor);
        }
        if (input && input.type === "file" && pickWithApp(input)) {
            event.preventDefault();
        }
    }, true);
    window.ladxrReceiveFile = function (inputId, name, base64) {
        var input = document.getElementById(inputId);
        if (!input) return;
        var binary = atob(base64);
        var bytes = new Uint8Array(binary.length);
        for (var i = 0; i < binary.length; i++) bytes[i] = binary.charCodeAt(i);
        var transfer = new DataTransfer();
        transfer.items.add(new File([bytes], name));
        input.files = transfer.files;
        input.dispatchEvent(new Event("change", { bubbles: true }));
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
    // On a touch screen a tap shows the hint of the ROM/Randomize buttons and hides the other button.
    function removeButtonHints() {
        ["rom", "submitbutton"].forEach(function (id) {
            var element = document.getElementById(id);
            var container = element && element.closest(".tooltip");
            if (container) container.classList.remove("tooltip");
        });
    }
    function onReady() {
        addSaveFolderBar();
        removeButtonHints();
    }
    if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", onReady);
    } else {
        onReady();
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
