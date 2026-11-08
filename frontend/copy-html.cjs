const fs = require("fs");
const path = require("path");

const source = path.join(__dirname, "index.html");
const destination = path.join(__dirname, "../backend/dist/index.html");

fs.copyFileSync(source, destination);
console.log("Frontend built into backend/dist");
