说明文件：
一、english-wordnet-2025-plus-stardict是本地英语字典，提供本地离线查词。
二、workflow_api.json是调用comfy服务（本机）来生成图片。
三、使用edit进行命令行编辑。
四、用python从生词本excel文件中提取红色单词后输出到kingsoft_input.txt，将此文件导出到金山词霸生成新的生词本》批量管理》移动到》我的生词本
五、金山词霸生词本导出后生成本地用户下载文件夹中一个32位字母数字为文件名的docx文件。
六、word_card_kingsoft.py的功能是找到这个文件的最新时间版，并将其中的单词生成卡片，如果同名卡片已存在，则跳过。
七、确保comfy服务打开，因为生成卡片的过程中如网上找不到图，通过脚本调用comfy来生成图。
