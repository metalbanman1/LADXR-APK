"use strict";
// Injected into every page of the Android build by prepare_assets.py.
// WebView cannot handle <a download> links, so hand downloads to the native app instead.
(function () {
    if (!window.LADXRAndroid) return;

    // Settings: the page keeps them in the address (#...), which is lost when the app closes.
    // Save them in the app on every change and restore them on start (main page only).
    var onMainPage = /(^|\/)(index\.html)?$/.test(location.pathname);
    if (onMainPage && window.LADXRAndroid.loadSettings) {
        try {
            if (!location.hash || location.hash === "#") {
                var saved = window.LADXRAndroid.loadSettings();
                if (saved) history.replaceState(null, "", "#" + saved);
            }
        } catch (e) {
            console.log("Restoring settings failed: " + e);
        }
        window.addEventListener("hashchange", function () {
            window.LADXRAndroid.saveSettings(decodeURI(location.hash.replace(/^#/, "")));
        });
    }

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
    // Hints: on a touch screen a tap shows a hover hint over the controls next to it. Instead, each
    // hint gets a small "?" button that shows it in a popup.
    function showHint(text) {
        var overlay = document.createElement("div");
        overlay.style.cssText = "position: fixed; inset: 0; background: rgba(0,0,0,0.45); z-index: 10000; display: flex; align-items: center; justify-content: center; padding: 16px";
        var box = document.createElement("div");
        box.style.cssText = "background: #fff; color: #111; border-radius: 8px; padding: 16px; max-width: 520px; max-height: 80vh; overflow: auto; box-shadow: 0 4px 16px rgba(0,0,0,0.3)";
        var body = document.createElement("div");
        body.style.cssText = "white-space: pre-line; margin-bottom: 12px";
        body.textContent = text;
        var ok = document.createElement("button");
        ok.textContent = "OK";
        ok.className = "primary";
        ok.style.cssText = "margin: 0; float: right";
        box.appendChild(body);
        box.appendChild(ok);
        overlay.appendChild(box);
        function close() { overlay.remove(); }
        ok.onclick = close;
        overlay.onclick = function (event) { if (event.target === overlay) close(); };
        document.body.appendChild(overlay);
    }
    function convertHints(root) {
        var hinted = (root.matches && root.matches(".tooltip[aria-label]")) ? [root] : [];
        if (root.querySelectorAll) hinted = hinted.concat(Array.prototype.slice.call(root.querySelectorAll(".tooltip[aria-label]")));
        hinted.forEach(function (element) {
            var text = (element.getAttribute("aria-label") || "").trim();
            element.classList.remove("tooltip");
            if (!text || element.querySelector(":scope > .hint-button")) return;
            var button = document.createElement("button");
            button.type = "button";
            button.className = "hint-button";
            button.textContent = "?";
            button.setAttribute("aria-label", "Explain");
            button.style.cssText = "flex: 0 0 auto; width: 2em; min-width: 2em; height: 2em; margin: auto 4px; padding: 0; border-radius: 50%; font-weight: bold; line-height: 2em; align-self: center";
            button.onclick = function (event) { event.preventDefault(); event.stopPropagation(); showHint(text); };
            if (element.querySelector("#romlabel, #submitbutton")) {
                // The two big buttons: put the "?" on the same line
                element.style.display = "flex";
                element.style.alignItems = "center";
                var control = element.querySelector("#romlabel, #submitbutton");
                control.style.flex = "1 1 auto";
                control.style.width = "auto";
            } else {
                if (getComputedStyle(element).display !== "flex") {
                    element.style.display = "flex";
                    element.style.alignItems = "center";
                }
                // Let the setting's field fill the row, as before
                Array.prototype.forEach.call(element.querySelectorAll(":scope > select, :scope > input:not([type=checkbox])"), function (field) {
                    field.style.flex = "1 1 auto";
                    field.style.minWidth = "0";
                });
            }
            element.appendChild(button);
        });
    }
    function onReady() {
        addSaveFolderBar();
        convertHints(document.body);
        // Settings are built after the page loads
        new MutationObserver(function (mutations) {
            mutations.forEach(function (mutation) {
                mutation.addedNodes.forEach(function (node) { if (node.nodeType === 1) convertHints(node); });
            });
        }).observe(document.body, { childList: true, subtree: true });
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
