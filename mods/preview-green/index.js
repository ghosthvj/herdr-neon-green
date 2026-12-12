// Node (24.x) runs a directory handed to --test as one module, so this entry
// loads the tests beside main.js:
//     node --test mods/preview-green/
// The individual files still run on their own:
//     node --test mods/preview-green/*.test.mjs
import("./main.test.mjs").then(() => {}, error => {
  console.error(error);
  process.exitCode = 1;
});
