import { createApp } from 'vue'
import App from './App.vue'
import router from './router'
import { setupAntd } from './plugins'
import 'ant-design-vue/dist/reset.css'
import './style.css'

const app = createApp(App)
setupAntd(app)
app.use(router)
app.mount('#app')
