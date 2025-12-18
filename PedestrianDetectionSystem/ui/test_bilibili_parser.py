import subprocess
import json
import sys

def get_bilibili_stream_url(bilibili_url):
    """
    使用 you-get 解析 Bilibili 视频的真实流媒体地址。
    """
    # 清理一下URL，防止用户粘贴了多余的文字
    bilibili_url = bilibili_url.strip()
    if not bilibili_url:
        print("错误：URL为空。")
        return None

    print(f"\n正在解析链接: {bilibili_url}")
    print("请稍候...")
    try:
        # 构建 you-get 命令，使用 --json 参数让它输出结构化数据
        command = ["you-get", "--json", bilibili_url]
        
        # 使用 subprocess 运行命令并捕获输出
        # 使用 startupinfo 来隐藏Windows下的命令行窗口
        startupinfo = None
        if sys.platform == 'win32':
            startupinfo = subprocess.STARTUPINFO()
            startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
            startupinfo.wShowWindow = subprocess.SW_HIDE
        
        process = subprocess.Popen(
            command, 
            stdout=subprocess.PIPE, 
            stderr=subprocess.PIPE, 
            text=True, 
            encoding='utf-8',
            errors='ignore', # 增加错误忽略，提高兼容性
            startupinfo=startupinfo
        )

        stdout, stderr = process.communicate(timeout=30) # 设置30秒超时

        if process.returncode != 0:
            print(f"you-get 执行出错:\n{stderr}")
            return None

        # 解析 JSON 输出
        video_info = json.loads(stdout)
        
        # 提取视频流信息
        streams = video_info.get("streams", {})
        
        # 智能选择最佳流：优先找flv，再找mp4，最后随便选一个
        stream_to_use = None
        if 'flv' in streams:
            stream_to_use = streams['flv']
        elif 'mp4' in streams:
            stream_to_use = streams['mp4']
        elif streams:
            # 如果没有flv或mp4，就随便选一个质量看起来最高的
            stream_to_use = list(streams.values())[0]
        else:
            print("未找到可用的视频流。")
            return None
            
        # 视频流通常是分段的，我们取第一段的地址
        if stream_to_use and stream_to_use.get('src'):
            real_url = stream_to_use['src'][0]
            print(f"✅ 解析成功！")
            return real_url
        else:
            print("解析出的流信息中不包含 'src' 字段。")
            return None

    except subprocess.TimeoutExpired:
        print("❌ 解析超时，请检查网络连接或URL是否正确。")
        return None
    except json.JSONDecodeError:
        print("❌ 解析JSON失败。可能是you-get返回了非预期的内容。")
        print(f"原始输出: {stdout}")
        return None
    except Exception as e:
        print(f"❌ 解析过程中发生未知错误: {e}")
        return None

# --- 主程序入口：添加了手动输入和循环功能 ---
if __name__ == "__main__":
    print("--- Bilibili 视频流解析工具 (基于 you-get) ---")
    while True:
        # 1. 获取用户输入
        user_url = input("\n请输入Bilibili视频链接 (或直接按回车退出): ")
        
        # 2. 检查输入是否为空，如果为空则退出循环
        if not user_url:
            print("程序已退出。")
            break
        
        # 3. 调用核心解析函数
        real_stream_url = get_bilibili_stream_url(user_url)
        
        # 4. 显示结果
        if real_stream_url:
            print("\n--- 📝 解析结果 ---")
            print(f"成功获取流地址: {real_stream_url}")
            print("现在，您可以将这个地址用于 cv2.VideoCapture() 或其他播放器。")
            print("-" * 20)
        else:
            print("\n--- ❌ 解析失败 ---")
            print("未能获取到有效的视频流地址，请检查链接或网络后重试。")
            print("-" * 20)
