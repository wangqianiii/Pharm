import os
import json
import requests
from tqdm import tqdm
import configparser
from datetime import datetime


class DGIDBUpdater:
    def __init__(self, config_path='../conf/drugkb_test.config'):
        """
        初始化配置和版本文件路径。
        :param config_path: 配置文件路径
        """
        self.config = configparser.ConfigParser()
        self.config.read(config_path)
        self.version_file = os.path.join(os.path.dirname(config_path), 'dgidb_version.json')

        # 从配置中读取数据下载 URL 和版本 API
        self.data_urls = [
            self.config.get('dgidb', f'source_url_{i + 1}')
            for i in range(int(self.config.get('dgidb', 'data_path_num')))
        ]
        self.data_paths = [
            self.config.get('dgidb', f'data_path_{i + 1}')
            for i in range(int(self.config.get('dgidb', 'data_path_num')))
        ]
        self.version_api = self.config.get('dgidb', 'version_api', fallback=None)

    def get_latest_version(self):
        """
        从 DGIdb API 获取最新版本号。
        :return: 版本号字符串（如 'v4.2.0'），失败返回 None
        """
        if not self.version_api:
            print("Warning: No version API configured. Skipping version check.")
            return None

        try:
            response = requests.get(self.version_api, timeout=10)
            response.raise_for_status()
            return response.json().get("version")
        except Exception as e:
            print(f"Failed to fetch latest version: {e}")
            return None

    def load_local_version(self):
        """
        加载本地存储的版本号。
        :return: 本地版本号字符串，如果文件不存在返回 None
        """
        if os.path.exists(self.version_file):
            with open(self.version_file, 'r') as f:
                return json.load(f).get("version")
        return None

    def save_local_version(self, version):
        """
        保存当前版本号到本地文件。
        :param version: 版本号字符串
        """
        with open(self.version_file, 'w') as f:
            json.dump({
                "version": version,
                "last_updated": datetime.now().isoformat()
            }, f, indent=2)

    def download_file(self, url, save_path):
        """
        下载文件并显示进度条。
        :param url: 文件下载 URL
        :param save_path: 本地保存路径
        """
        os.makedirs(os.path.dirname(save_path), exist_ok=True)
        print(f"Downloading {url.split('/')[-1]}...")

        try:
            response = requests.get(url, stream=True, timeout=30)
            response.raise_for_status()
            total_size = int(response.headers.get('content-length', 0))

            with open(save_path, 'wb') as f, tqdm(
                    total=total_size,
                    unit='B',
                    unit_scale=True,
                    desc=os.path.basename(save_path)
            ) as pbar:
                for chunk in response.iter_content(chunk_size=8192):
                    f.write(chunk)
                    pbar.update(len(chunk))
            print(f"Downloaded to: {save_path}")
        except Exception as e:
            print(f"Download failed: {e}")
            raise

    def check_and_update(self):
        """
        主逻辑：检查版本并更新数据。
        :return: True 表示已更新，False 表示无更新或失败
        """
        latest_version = self.get_latest_version()
        current_version = self.load_local_version()

        if not latest_version:
            return False

        if latest_version != current_version:
            print(f"Updating from {current_version} to {latest_version}...")
            try:
                # 下载所有数据文件
                for url, path in zip(self.data_urls, self.data_paths):
                    self.download_file(url, os.path.join(path, url.split('/')[-1]))

                # 更新本地版本记录
                self.save_local_version(latest_version)
                return True
            except Exception as e:
                print(f"Update failed: {e}")
                return False
        else:
            print("Already up to date.")
            return False


if __name__ == '__main__':
    updater = DGIDBUpdater()
    if updater.check_and_update():
        print("Data updated successfully. Run DGIDBParser to reload data.")
    else:
        print("No updates required.")