const btnEl = document.querySelector(".btn");
const inputEl = document.getElementById("input");
const copyEl = document.querySelector(".fa-copy");
const alertEl = document.querySelector(".alert-container");
let alertTimeout;

btnEl.addEventListener("click", () =>{
    creatPassword();
} )

copyEl.addEventListener("click", () =>{
    copyPassword();
    alertEl.classList.remove("active");
});

function creatPassword(){
    const chars = "0123456789abcdefghijklmnopqrstuvwxyz!@#$%^&*()ABCDEFGHIJKLMNOPQRSTUVWXYZ";
    const passwordLength = 15;
    let password = ""
    for (let index = 0; index < passwordLength; index++) {
        const randomNum = Math.floor(Math.random() * chars.length);
        password += chars.substring(randomNum, randomNum + 1);
    }
    inputEl.value = password;
    alertEl.innerText = "Password copied to clipboard";
}

async function copyPassword() {
    if (!inputEl.value) return;

    inputEl.select();

    try {
        await navigator.clipboard.writeText(inputEl.value);
        alertEl.textContent = "Password copied to clipboard";
    } catch (error) {
        alertEl.textContent = "Gagal menyalin password";
        console.error("Clipboard copy failed:", error);
    }

    alertEl.classList.add("show");
    clearTimeout(alertTimeout);
    alertTimeout = setTimeout(() => alertEl.classList.remove("show"), 2000);
}
