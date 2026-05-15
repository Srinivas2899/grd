const absentToggles = document.querySelectorAll(".absent-toggle");
const totalCount = document.getElementById("totalCount");
const presentCount = document.getElementById("presentCount");
const absentCount = document.getElementById("absentCount");
const searchInput = document.getElementById("searchInput");
const studentCards = document.querySelectorAll(".student-card");

function updateCounts() {
    const total = absentToggles.length;
    let absent = 0;

    absentToggles.forEach(function (toggle) {
        if (toggle.checked) {
            absent++;
        }
    });

    const present = total - absent;

    if (totalCount) {
        totalCount.textContent = total;
    }

    if (presentCount) {
        presentCount.textContent = present;
    }

    if (absentCount) {
        absentCount.textContent = absent;
    }
}

absentToggles.forEach(function (toggle) {
    toggle.addEventListener("change", updateCounts);
});

if (searchInput) {
    searchInput.addEventListener("input", function () {
        const searchValue = searchInput.value.toLowerCase();

        studentCards.forEach(function (card) {
            const studentName = card.innerText.toLowerCase();

            if (studentName.includes(searchValue)) {
                card.style.display = "flex";
            } else {
                card.style.display = "none";
            }
        });
    });
}

updateCounts();