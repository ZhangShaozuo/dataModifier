# dataModifier

EW6 1.8.8 本地存档工具（MuMu Android 15），需要 Python 3（`python` 命令）。

本地仓库：`C:\games\ew6\dataModifier`。以下命令在 **Windows CMD** 中执行，模拟器保持运行。

## 一键操作

在 CMD 中运行：

```cmd
cd /d C:\games\ew6\dataModifier
git pull
modify.bat
```

输入战役场数（例如 180），脚本自动连接 ADB、执行 adb root 并检查 Root、关闭游戏、备份、生成修改后的存档、写回并回读校验。执行成功后手动打开游戏。

## 修改战术手稿、金质月桂叶、帝国银币

```cmd
cd /d C:\games\ew6\dataModifier
git pull
modify.bat items
```

脚本先连接模拟器并备份存档，然后显示当前余额，依次输入三种资源的增加量（不是最终数量）。例如当前战术手稿为 30，输入 100 后变为 130。留空或输入 0 表示不修改。增加后的余额不得超过本工具的上限 999，否则停止写入。原来的 `modify.bat` 不带参数仍然按战役场数修改金币和勋章。

| 资源 | 道具 ID | Python 参数 |
|---|---:|---|
| 战术手稿 | 212 | `--manuscript` |
| 金质月桂叶 | 213 | `--laurel` |
| 帝国银币 | 214 | `--silver` |

资源与金币、勋章位于同一个 `headquarter.sav`（`CorpsArgs.Items`，字段 22）。只修改对应道具的 `count`，不修改 `status`、关卡进度、购买记录及其他道具。如果目标道具显示 not present，脚本不会凭空创建道具记录；先在游戏中获得该资源再修改。

### 手动修改（已导出存档）

```cmd
cd /d C:\games\ew6\dataModifier
python ew6_local_editor.py headquarter.sav
python ew6_local_editor.py headquarter.sav --manuscript 100 --laurel 50 --silver 200
python ew6_local_editor.py headquarter.sav --manuscript 100 --laurel 50 --silver 200 --output headquarter_items.sav
```

上述命令分别增加 100 战术手稿、50 金质月桂叶、200 帝国银币。第二条 Python 命令只预览，第三条生成新文件；只想改一种资源时仅传该参数即可。手动写回时参考第 6、7 步，将输入文件改为 `headquarter_items.sav`。

每次原始备份和输出放在仓库下 `backups\时间戳\`，不会覆盖上次备份。如写回或验证失败，脚本会尝试恢复原始文件并验证。默认端口 127.0.0.1:16416，如有变化修改 `modify.bat` 开头的 DEV。可在 `nx_main` 目录执行 `MuMuManager.exe info -v all` 查看实际 `adb_port`。

以下是手动操作及恢复指令。

## 1. 进入 ADB 目录，连接模拟器

```cmd
cd /d "C:\Program Files\Netease\MuMuPlayerGlobal-12.0\shell"
adb connect 127.0.0.1:16416
adb -s 127.0.0.1:16416 root
timeout /t 2 /nobreak >nul
adb connect 127.0.0.1:16416
adb devices -l
adb -s 127.0.0.1:16416 shell id
```

每次连接后执行 `adb root`，等待 adbd 重启并重新连接，确认返回 `uid=0(root)` 后继续。

## 2. 设置 CMD 变量

```cmd
set "DEV=127.0.0.1:16416"
set "PKG=com.easytech.android.ew6"
set "SAVEDIR=/data/data/%PKG%"
set "WORK=C:\games\ew6\dataModifier"
```

变量只在当前 CMD 窗口生效。换窗口需重新设置；换模拟器实例时修改 DEV。

## 3. 关闭游戏，导出存档

```cmd
adb -s %DEV% shell am force-stop %PKG%
adb -s %DEV% pull "%SAVEDIR%/headquarter.sav" "%WORK%\headquarter.sav"
adb -s %DEV% pull "%SAVEDIR%/headquarter.bak" "%WORK%\headquarter.bak"
```

两个文件直接保存在克隆目录中。若要保留上一次的备份，先将旧文件另存，再执行 pull。

## 4. 读取金币和勋章

```cmd
python "%WORK%\ew6_local_editor.py" "%WORK%\headquarter.sav"
```

- Money：金币；Medal：勋章。
- costMoney、costMedal：累计消耗。
- Tactical manuscript (212)、Gold laurel (213)、Imperial silver (214)：三种资源余额；not present 表示存档中未找到对应记录。
- Original checksum: OK：本地校验通过。

## 5. 生成修改后的存档

每场按 1600 金币、40 勋章计算。180 场增加 288000 金币、7200 勋章。

```cmd
python "%WORK%\ew6_local_editor.py" "%WORK%\headquarter.sav" --battles 180 --output "%WORK%\headquarter_180.sav"
```

省略 `--output` 及其路径即可只预览，不写文件。重复操作时如果输出已存在，先将旧输出改名，再执行。修改场数时同步修改后续命令中的文件名。

## 6. 写回离线模拟器

确认游戏仍然关闭。

```cmd
adb -s %DEV% push "%WORK%\headquarter_180.sav" /data/local/tmp/ew6_180.sav
adb -s %DEV% shell "cat /data/local/tmp/ew6_180.sav > %SAVEDIR%/headquarter.sav"
adb -s %DEV% shell "cat /data/local/tmp/ew6_180.sav > %SAVEDIR%/headquarter.bak"
adb -s %DEV% shell sync
```

## 7. 验证并打开游戏

```cmd
adb -s %DEV% pull "%SAVEDIR%/headquarter.sav" "%WORK%\readback.sav"
python "%WORK%\ew6_local_editor.py" "%WORK%\readback.sav"
fc /b "%WORK%\headquarter_180.sav" "%WORK%\readback.sav"
adb -s %DEV% shell rm /data/local/tmp/ew6_180.sav
```

确认数值正确后，手动打开游戏。

## 8. 如需恢复原存档

```cmd
adb -s %DEV% shell am force-stop %PKG%
adb -s %DEV% push "%WORK%\headquarter.sav" /data/local/tmp/ew6_restore.sav
adb -s %DEV% push "%WORK%\headquarter.bak" /data/local/tmp/ew6_restore.bak
adb -s %DEV% shell "cat /data/local/tmp/ew6_restore.sav > %SAVEDIR%/headquarter.sav"
adb -s %DEV% shell "cat /data/local/tmp/ew6_restore.bak > %SAVEDIR%/headquarter.bak"
adb -s %DEV% shell sync
adb -s %DEV% shell rm /data/local/tmp/ew6_restore.sav /data/local/tmp/ew6_restore.bak
```

## 更新脚本

```cmd
git -C "C:\games\ew6\dataModifier" pull
```

金币、勋章的本地余额修改已在 MuMu 实测生效。三种资源编辑以反编译的存档协议及构造存档测试验证，尚未在实际 MuMu 实例验证。不修改关卡、购买记录及累计消耗，不处理云端校验。存档文件已加入 .gitignore，不随 Git 提交。
