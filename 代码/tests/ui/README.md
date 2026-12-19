# 界面自动化检查

需要 `pip install playwright` 和 `playwright install chromium`。没装时这些测试会自动跳过。

    python -m unittest tests.ui.test_ui -v

脚本会自己启动程序、放一个测试作品到 `输出/__uitest__/`，测完删除。
检查内容：顶栏面板行为一致、外观滑块对所有页面一致、页面打开动画一致、看图能解析 ComfyUI 提示词、窄窗口不溢出。
