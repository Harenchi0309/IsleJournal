import { copyFileSync, mkdirSync } from 'node:fs'
const destination = '../wwwroot/app/bootstrap/'
mkdirSync(destination, { recursive: true })
for (const file of ['LICENSE', 'dist/css/bootstrap.min.css', 'dist/js/bootstrap.bundle.min.js']) {
  copyFileSync('node_modules/bootstrap/' + file, destination + file.split('/').pop())
}
