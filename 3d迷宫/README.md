# 真 3D 立方体迷宫

这是一个独立的 Pygame 原型：迷宫不是“3D 视角下的二维地图”，而是 `宽 × 高 × 深` 的立方体网格，玩家可以沿路径向前、后、左、右、上、下六个方向移动。

## 运行

```powershell
python .\3d迷宫.py
```

如果在上级目录运行：

```powershell
python .\迷宫\3d迷宫\3d迷宫.py
```

## 操作

- `W/S`：按屏幕视角远离 / 靠近玩家方向单步移动
- `A/D`：按屏幕视角向左 / 向右单步移动
- `Space`：向上单步移动
- `Shift`：向下单步移动
- `方向键` 或鼠标左键拖动：旋转观察视角
- 鼠标滚轮：缩放
- `H`：切换透视模式，隐藏体块并改用三维连线显示通道
- `1/2/3/4`：分别演示 `BFS`、`DFS`、`A*`、`Dijkstra` 求解过程
- `R`：重新生成迷宫
- `F1`：显示 / 隐藏帮助
- `Esc`：退出

## 视觉设计

- 普通模式显示由可走道路组成的实体块迷宫；相邻道路体素会无缝填充，连续通道看起来像长方体管道。
- 道路块会剔除内部接触面，并只在整条通道的外轮廓画低亮细线，不再给每个小立方体单独画白边。
- 透视模式隐藏体块，改用节点到节点的三维连线显示通道；线条继续分段排序，但中间分段不再显示圆点。
- 求解动画沿用二维迷宫的高饱和渐变风格：搜索阶段显示彩色搜索线，最终路径显示更粗的彩虹描边连线；圆点只保留在拐角、端点和岔路处。
- 右侧提供 `XY`、`XZ`、`YZ` 三张当前切片小地图；小地图会按窗口高度动态缩小并保持在屏幕内，`XY` 图中蓝点表示可向上跳，橙圈表示可向下跳。

## 配置

主要参数位于 `3d迷宫.py` 顶部的 `GameConfig`：

- `maze_width` / `maze_height` / `maze_depth`：三维迷宫尺寸
- `seed`：随机种子，设为整数可复现同一个迷宫
- `screen_width` / `screen_height`：期望窗口尺寸；实际窗口会随迷宫尺寸自动增大，但会按当前显示器尺寸扣除安全留白，避免窗口上边缘或底部出屏
- `max_screen_width` / `max_screen_height`：自动窗口尺寸上限
- `scene_margin` / `window_margin_x` / `window_margin_y`：主迷宫居中边距，以及限制窗口不贴边、不出屏的安全留白
- `auto_fit_padding`：主迷宫自动缩放到可视区域时保留的安全比例
- `cube_size`：普通模式道路体块粗细，默认为 `1.0` 时相邻道路会贴合连接
- `xray_line_width` / `solution_line_width`：透视线条和最终路径粗细
- `local_line_width` / `line_outline_extra`：玩家附近通道线和白色描边粗细
- `channel_outline_width` / `channel_outline_alpha`：普通模式通道外轮廓线粗细和透明度
- `line_depth_segments`：线条分段深度排序数量，数值越高交叉遮挡越稳定
- `map_tile_size` / `min_map_tile_size` / `map_panel_margin`：右侧切片小地图单元大小、自动缩放参考下限和屏幕边距
- `search_steps_per_frame` / `path_steps_per_frame`：求解演示速度

## 性能说明

- 普通模式会跳过相邻道路之间的内部面，减少多余多边形绘制。
- 背景渐变已缓存为一张 Surface，每帧不再重复逐行绘制。
- 如果迷宫尺寸继续增大，优先降低 `line_depth_segments`、关闭求解动画，或减少 `maze_width` / `maze_height` / `maze_depth`。

## 生成算法

- 迷宫使用随机 Prim 生成树，比递归回溯更容易产生支路和死路，求解路径通常不会贴着整张迷宫绕一大圈。
