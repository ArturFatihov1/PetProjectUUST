(function () {
    "use strict";

    document.querySelectorAll("[data-open-dialog]").forEach(function (button) {
        button.addEventListener("click", function () {
            var dialog = document.getElementById(button.dataset.openDialog);
            if (!dialog) {
                return;
            }
            if (typeof dialog.showModal === "function") {
                dialog.showModal();
            } else {
                dialog.setAttribute("open", "");
            }
        });
    });

    document.querySelectorAll("[data-close-dialog]").forEach(function (button) {
        button.addEventListener("click", function () {
            var dialog = button.closest("dialog");
            if (dialog) {
                dialog.close();
            }
        });
    });

    document.querySelectorAll("dialog").forEach(function (dialog) {
        dialog.addEventListener("click", function (event) {
            if (event.target === dialog) {
                dialog.close();
            }
        });
    });

    var imageInput = document.querySelector("#image");
    var preview = document.querySelector("#image-preview");

    if (imageInput && preview) {
        var fallback = preview.querySelector(".event-cover__fallback");

        var showImage = function (url) {
            var image = preview.querySelector("img");
            if (!url) {
                if (image) {
                    image.remove();
                }
                if (fallback) {
                    fallback.style.display = "";
                }
                return;
            }
            if (!image) {
                image = document.createElement("img");
                image.alt = "";
                image.addEventListener("error", function () {
                    image.remove();
                });
                preview.appendChild(image);
            }
            image.src = url;
            if (fallback) {
                fallback.style.display = "none";
            }
        };

        imageInput.addEventListener("input", function () {
            showImage(imageInput.value.trim());
        });
    }
})();
