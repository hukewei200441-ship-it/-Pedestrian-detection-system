import subprocess
import os
import sys
import re

def get_bilibili_stream_url(url: str) -> str | None:
    """
    使用 yt-dlp 解析 Bilibili 视频的真实流地址。
    最终版：专门请求最佳质量的纯视频流（bestvideo），以兼容分离音视频的视频源。
    """
    print(f"接收到原始输入: {url}")

    url_pattern = re.compile(r'https?://[^\s]+')
    match = url_pattern.search(url)

    if not match:
        print("错误: 未能在输入中找到有效的URL。")
        return None

    clean_url = match.group(0)
    print(f"提取到的纯净URL: {clean_url}")
    print("正在调用 yt-dlp 解析器...")
    
    try:
        # --- 最终修改：明确请求最佳质量的纯视频流 ---
        # 对于音视频分离的源（如高清B站视频），这是最稳妥的获取可播放视频的方法。
        command = ['yt-dlp', '-g', '-f', 'bestvideo', clean_url] 

        output_encoding = 'gbk' if os.name == 'nt' else 'utf-8'
        
        startupinfo = None
        if os.name == 'nt':
            startupinfo = subprocess.STARTUPINFO()
            startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
            startupinfo.wShowWindow = subprocess.SW_HIDE

        result = subprocess.run(
            command, 
            capture_output=True, 
            text=True, 
            check=False,
            startupinfo=startupinfo,
            encoding=output_encoding,
            errors='ignore'
        )

        if result.returncode == 0 and result.stdout:
            stream_url = result.stdout.strip().splitlines()[0]
            print(f"yt-dlp 解析成功 (纯视频模式), URL: {stream_url[:50]}...")
            return stream_url
        else:
            print("yt-dlp 执行出错:")
            print(result.stderr if result.stderr else "没有收到明确的错误信息。")
            return None
            
    except FileNotFoundError:
        print("错误: 'yt-dlp' 命令未找到。")
        print("请确认您已经通过 'pip install yt-dlp' 安装了它。")
        return None
    except Exception as e:
        print(f"调用 yt-dlp 时发生未知错误: {e}")
        return None
