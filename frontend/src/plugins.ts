import type { App } from 'vue'
import {
  Button,
  Card,
  Col,
  DatePicker,
  Divider,
  Form,
  Input,
  InputNumber,
  Layout,
  Menu,
  Progress,
  Row,
  Select,
  Space,
  Statistic,
  Tag,
  Timeline,
  message,
} from 'ant-design-vue'

const components = [
  Button,
  Card,
  Col,
  DatePicker,
  Divider,
  Form,
  Input,
  InputNumber,
  Layout,
  Menu,
  Progress,
  Row,
  Select,
  Space,
  Statistic,
  Tag,
  Timeline,
]

export function setupAntd(app: App) {
  components.forEach((component) => app.use(component))
  app.config.globalProperties.$message = message
}
