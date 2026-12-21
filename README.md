# dataModifier

《欧陆战争6：1804》（EW6）本地存档读取与编辑工具，适用于已启用 ADB 调试、具备 Root 权限的 MuMu 模拟器离线测试实例。

- 已验证环境：MuMuPlayerGlobal 12.0、Android 包名 `com.easytech.android.ew6`、EW6 1.8.8 存档格式。
- Python 3，仅使用标准库，不需要安装第三方模块。
- 可读取金币、勋章及累计消耗，按指定场数计算余额增量。
- 输出独立存档，保留原始文件，验证本地文件长度、校验值和非目标字段。
- 本地修改后的存档已在 MuMu 中人工确认生效；不代表云端服务接受该存档。

## 1. 进入 MuMu 的 ADB 目录

启动 MuMu 模拟器实例，保持模拟器运行。以下命令在 Windows CMD（命令提示符）执行，不是在 Android shell 中执行。

```cmd
cd /d "C:\Program Files\Netease\MuMuPlayerGlobal-12.0\shell"
```

如果安装位置不同，在实际安装目录中找到 `adb.exe` 并进入其所在目录。

## 2. 连接模拟器并检查 Root

示例使用 ADB 端口 16384；多开实例的端口可能不同，请以实际实例为准。

```cmd
adb connect 127.0.0.1:16384
adb devices -l
adb -s 127.0.0.1:16384 shell id
```

如返回 `uid=0(root)`，继续下一步。若没有 Root，可尝试以下命令（取决于模拟器配置）：

```cmd
adb -s 127.0.0.1:16384 root
adb connect 127.0.0.1:16384
adb -s 127.0.0.1:16384 shell id
```

如连接失败，在 MuMu 多开管理器确认实例已运行、ADB 调试已启用及正确端口。

为后续命令设置设备、包名和本机工作目录：

```cmd
set "DEV=127.0.0.1:16384"
set "PKG=com.easytech.android.ew6"
set "SAVEDIR=/data/data/%PKG%"
set "WORK=C:\EW6_Test\run01"
```

每次操作使用一个新的 `WORK` 目录（例如 run02），防止覆盖原始备份。

## 3. 获取工具

安装 Python 3，检查：

```cmd
py --version
```

若安装了 Git，首次下载可直接执行：

```cmd
git clone https://github.com/ZhangShaozuo/dataModifier.git C:\EW6_Tool
```

或者从仓库直接下载 `ew6_local_editor.py` 并放入 `C:\EW6_Tool`。已有仓库可执行 `git -C C:\EW6_Tool pull` 更新工具。

## 4. 停止游戏并备份原始存档

关闭的是游戏进程，不是模拟器实例。游戏运行时可能将内存中的数据写回磁盘。

```cmd
adb -s %DEV% shell am force-stop %PKG%
adb -s %DEV% shell ls -lah %SAVEDIR%
mkdir "%WORK%"
adb -s %DEV% pull "%SAVEDIR%/headquarter.sav" "%WORK%\headquarter.sav"
adb -s %DEV% pull "%SAVEDIR%/headquarter.bak" "%WORK%\headquarter.bak"
```

保留这两份原始文件，用于恢复。不要继续操作直到备份成功。

## 5. 查询当前金币和勋章

```cmd
py C:\EW6_Tool\ew6_local_editor.py "%WORK%\headquarter.sav"
```

输出包含：

| 字段 | 含义 |
| --- | --- |
| Money | 当前金币 |
| Medal | 当前勋章 |
| costMoney | 累计消耗金币 |
| costMedal | 累计消耗勋章 |

若返回 `Original checksum: OK`，表示通过工具的本地存档格式和完整性检查。

## 6. 计算180场对应的资源并生成新存档

本示例的资源增量设定为每场 1600 金币、40 勋章。180 场对应增加 288000 金币、7200 勋章。

先预览（不写入）：

```cmd
py C:\EW6_Tool\ew6_local_editor.py "%WORK%\headquarter.sav" --battles 180
```

确认结果后生成副本：

```cmd
py C:\EW6_Tool\ew6_local_editor.py "%WORK%\headquarter.sav" --battles 180 --output "%WORK%\headquarter_180.sav"
```

工具只调整金币与勋章余额；不修改实际战役完成记录、购买记录、累计消耗或其他进度。它会验证输出文件的一致性。若出现错误，请不要导入。工具不会覆盖已经存在的输出文件。

如需改变场数，将 `180` 和输出文件名改为相应数值即可。请每次以最新导出的存档为基础，避免覆盖后续正常游戏进度。

## 7. 导入离线测试实例

确认游戏仍然关闭，且选择了正确的离线实例。以下操作会写入该实例的两个总部存档文件。

```cmd
adb -s %DEV% shell am force-stop %PKG%
adb -s %DEV% push "%WORK%\headquarter_180.sav" /data/local/tmp/ew6_180.sav
adb -s %DEV% shell "cat /data/local/tmp/ew6_180.sav > %SAVEDIR%/headquarter.sav"
adb -s %DEV% shell "cat /data/local/tmp/ew6_180.sav > %SAVEDIR%/headquarter.bak"
adb -s %DEV% shell sync
```

通过向已有文件写入内容，保留原文件的所有者与权限。保持原始备份在 PC 上。

## 8. 回读验证并打开游戏

```cmd
adb -s %DEV% pull "%SAVEDIR%/headquarter.sav" "%WORK%\readback.sav"
py C:\EW6_Tool\ew6_local_editor.py "%WORK%\readback.sav"
fc /b "%WORK%\headquarter_180.sav" "%WORK%\readback.sav"
adb -s %DEV% shell rm /data/local/tmp/ew6_180.sav
```

确认回读余额正确且文件内容一致后，在 MuMu 中手动打开游戏，检查金币与勋章显示。

## 9. 还原原始存档

如果需要恢复，先关闭游戏，将第 4 步保存的主文件与备份分别恢复：

```cmd
adb -s %DEV% shell am force-stop %PKG%
adb -s %DEV% push "%WORK%\headquarter.sav" /data/local/tmp/ew6_restore.sav
adb -s %DEV% push "%WORK%\headquarter.bak" /data/local/tmp/ew6_restore.bak
adb -s %DEV% shell "cat /data/local/tmp/ew6_restore.sav > %SAVEDIR%/headquarter.sav"
adb -s %DEV% shell "cat /data/local/tmp/ew6_restore.bak > %SAVEDIR%/headquarter.bak"
adb -s %DEV% shell sync
adb -s %DEV% shell rm /data/local/tmp/ew6_restore.sav /data/local/tmp/ew6_restore.bak
```

重新打开游戏。

## 说明

- `headquarter.sav` 保存玩家资产与进度，`headquarter.bak` 是其备份；不需要修改战役、征服等战斗存档。
- 读取与编辑使用的是游戏总部存档的二进制 Protobuf 结构。数字变化会影响文件内部完整性字段；工具生成副本后重新进行本地校验。
- 本工具只用于本地离线存档实验，不处理云端数据、购买权益或服务器校验。
- 仓库不包含真实存档、账号标识、Cookie、APK 或个人数据。
