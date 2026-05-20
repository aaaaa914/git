from direct.showbase.ShowBase import ShowBase
from panda3d.core import Point3

class MyApp(ShowBase):
    def __init__(self):
        ShowBase.__init__(self)

        # 加载一个内置的立方体模型（box）
        # 注意：'models/box' 是 Panda3D 自带的示例模型路径
        self.cube = self.loader.loadModel("models/box") 
        
        # 将立方体添加到场景图中，使其可见
        self.cube.reparentTo(self.render) 
        
        # 将立方体放置在 3D 空间中的 (0, 10, 0) 坐标点
        self.cube.setPos(Point3(0, 10, 0))

        # 添加一个任务，让立方体每帧都旋转
        self.taskMgr.add(self.spin_cube, "spinCubeTask")

    # 定义旋转任务函数
    def spin_cube(self, task):
        # 根据任务运行的时间计算旋转角度
        angle = task.time * 60 
        # 设置立方体的朝向 (航向, 俯仰, 翻滚)
        self.cube.setHpr(angle, angle, angle)
        # 返回 task.cont 表示该任务将持续运行
        return task.cont

# 创建应用程序实例并运行
app = MyApp()
app.run()