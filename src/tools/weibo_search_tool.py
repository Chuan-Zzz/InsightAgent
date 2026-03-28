# -*- coding: utf-8 -*-
"""
微博搜索工具 - 基于 weibo-search 项目的轻量级实现
"""
import os
import re
import json
import time
import csv
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional
from urllib.parse import quote
from dataclasses import dataclass, field, asdict

import requests


@dataclass
class WeiboItem:
    id: str = ""
    bid: str = ""
    user_id: str = ""
    screen_name: str = ""
    text: str = ""
    article_url: str = ""
    location: str = ""
    at_users: str = ""
    topics: str = ""
    reposts_count: int = 0
    comments_count: int = 0
    attitudes_count: int = 0
    created_at: str = ""
    source: str = ""
    pics: str = ""
    video_url: str = ""
    retweet_id: str = ""
    ip: str = ""
    user_authentication: str = ""
    vip_type: str = ""
    vip_level: int = 0


@dataclass
class SearchConfig:
    keywords: List[str] = field(default_factory=lambda: ["微博"])
    start_date: str = ""
    end_date: str = ""
    cookie: str = ""
    weibo_type: int = 0
    contain_type: int = 0
    region: List[str] = field(default_factory=lambda: ["全部"])
    further_threshold: int = 46
    limit_result: int = 0
    download_delay: float = 2.0
    output_dir: str = "data"


def convert_weibo_type(weibo_type: int) -> str:
    if weibo_type == 0:
        return '&typeall=1'
    elif weibo_type == 1:
        return '&scope=ori'
    elif weibo_type == 2:
        return '&xsort=hot'
    elif weibo_type == 3:
        return '&atten=1'
    elif weibo_type == 4:
        return '&vip=1'
    elif weibo_type == 5:
        return '&category=4'
    elif weibo_type == 6:
        return '&viewpoint=1'
    return '&typeall=1'


def convert_contain_type(contain_type: int) -> str:
    if contain_type == 0:
        return '&suball=1'
    elif contain_type == 1:
        return '&haspic=1'
    elif contain_type == 2:
        return '&hasvideo=1'
    elif contain_type == 3:
        return '&hasmusic=1'
    elif contain_type == 4:
        return '&haslink=1'
    return '&suball=1'


def clean_html_tags(text: str) -> str:
    if not text:
        return ""
    text = re.sub(r'<br\s*/?>', '\n', text)
    text = re.sub(r'<[^>]+>', '', text)
    text = text.replace('\u200b', '').replace('\ue627', '')
    return text.strip()


def extract_topics(text: str) -> List[str]:
    if not text:
        return []
    return re.findall(r'#([^#]+)#', text)


def extract_mentions(text: str) -> List[str]:
    if not text:
        return []
    return re.findall(r'@([^\s@:：]+)', text)


def get_ip_from_api(bid: str, cookie: str) -> str:
    """通过 API 获取微博 IP 信息"""
    if not bid:
        return ""
    
    url = f"https://weibo.com/ajax/statuses/show?id={bid}&locale=zh-CN"
    
    headers = {
        'Accept': 'application/json, text/plain, */*',
        'Accept-Language': 'zh-CN,zh;q=0.9',
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
        'Referer': 'https://weibo.com/',
        'X-Requested-With': 'XMLHttpRequest',
        'cookie': cookie
    }
    
    try:
        response = requests.get(url, headers=headers, timeout=10)
        if response.status_code == 200:
            data = response.json()
            
            ip_str = ""
            if 'region_name' in data:
                ip_str = data.get("region_name", "")
            elif 'source' in data and isinstance(data['source'], dict) and 'region' in data['source']:
                ip_str = data['source'].get('region', '')
            elif 'user' in data and isinstance(data['user'], dict) and 'location' in data['user']:
                ip_str = data['user'].get('location', '')
            elif 'created_at' in data and 'region_name' in str(data):
                for key in ['region_name', 'region', 'ip_location', 'publish_location']:
                    if key in data:
                        ip_str = data.get(key, "")
                        break
            
            if ip_str:
                ip_str = ip_str.strip()
                if '发布于' in ip_str:
                    ip_str = ip_str.replace('发布于', '').strip()
                ip_parts = ip_str.split()
                if ip_parts:
                    return ip_parts[-1]
                return ip_str
        return ""
    except Exception as e:
        print(f"[IP] 获取 IP 失败: {bid} - {e}", flush=True)
        return ""


def standardize_date(created_at: str) -> str:
    """标准化微博发布时间"""
    if not created_at:
        return ""
    
    created_at = created_at.strip()
    
    if "刚刚" in created_at:
        created_at = datetime.now().strftime("%Y-%m-%d %H:%M")
    elif "秒" in created_at:
        second = re.search(r'(\d+)', created_at)
        if second:
            second = timedelta(seconds=int(second.group(1)))
            created_at = (datetime.now() - second).strftime("%Y-%m-%d %H:%M")
    elif "分钟" in created_at:
        minute = re.search(r'(\d+)', created_at)
        if minute:
            minute = timedelta(minutes=int(minute.group(1)))
            created_at = (datetime.now() - minute).strftime("%Y-%m-%d %H:%M")
    elif "小时" in created_at:
        hour = re.search(r'(\d+)', created_at)
        if hour:
            hour = timedelta(hours=int(hour.group(1)))
            created_at = (datetime.now() - hour).strftime("%Y-%m-%d %H:%M")
    elif "今天" in created_at:
        today = datetime.now().strftime('%Y-%m-%d')
        time_match = re.search(r'(\d{2}:\d{2})', created_at)
        time_str = time_match.group(1) if time_match else "00:00"
        created_at = f"{today} {time_str}"
    elif '年' not in created_at:
        year = datetime.now().strftime("%Y")
        match = re.match(r'(\d{1,2})月(\d{1,2})日\s*(\d{2}:\d{2})?', created_at)
        if match:
            month = match.group(1).zfill(2)
            day = match.group(2).zfill(2)
            time_str = match.group(3) or "00:00"
            created_at = f"{year}-{month}-{day} {time_str}"
    
    return created_at


class WeiboSearcher:
    """微博搜索器 - 使用 s.weibo.com 搜索接口"""

    def __init__(self, config: SearchConfig):
        self.config = config
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
            "Accept-Encoding": "gzip, deflate, br",
            "Cookie": config.cookie,
            "Referer": "https://weibo.com/",
            "Connection": "keep-alive",
        })
        self.results: List[WeiboItem] = []
        self.result_count = 0

    def search(self, keyword: str, page: int = 1) -> List[WeiboItem]:
        """搜索单个关键词"""
        base_url = "https://s.weibo.com/weibo"
        
        encoded_keyword = quote(keyword, safe='')
        
        start_str = f"{self.config.start_date}-0"
        end_str = f"{self.config.end_date}-0"
        
        url = f"{base_url}?q={encoded_keyword}"
        url += convert_weibo_type(self.config.weibo_type)
        url += convert_contain_type(self.config.contain_type)
        url += f"&timescope=custom:{start_str}:{end_str}"
        url += f"&page={page}"
        
        print(f"[Search] 请求 URL: {url}", flush=True)
        
        try:
            response = self.session.get(url, timeout=30)
            print(f"[Search] 状态码: {response.status_code}", flush=True)
            
            if response.status_code != 200:
                print(f"[Error] HTTP 状态码：{response.status_code}", flush=True)
                return []
            
            from parsel import Selector
            selector = Selector(text=response.text)
            
            is_empty = selector.xpath('//div[@class="card card-no-result s-pt20b40"]')
            if is_empty:
                print(f"[Search] 当前页面搜索结果为空", flush=True)
                return []
            
            items = []
            cards = selector.xpath('//div[@class="card-wrap"]')
            print(f"[Search] 找到 {len(cards)} 个 card-wrap", flush=True)
            
            for card in cards:
                if self.config.limit_result > 0 and self.result_count >= self.config.limit_result:
                    print(f"[Search] 已达到限制数量：{self.config.limit_result}", flush=True)
                    break
                
                item = self.parse_card(card, keyword)
                if item:
                    items.append(item)
                    self.result_count += 1
                    print(f"[Search] 解析成功：{item.screen_name[:10]}... - {item.text[:30]}...", flush=True)
            
            return items
            
        except Exception as e:
            print(f"[Error] 搜索失败：{e}", flush=True)
            import traceback
            traceback.print_exc()
            return []
        
        finally:
            time.sleep(self.config.download_delay)

    def parse_card(self, card, keyword: str) -> Optional[WeiboItem]:
        """解析微博卡片 - 参考 weibo-search 项目的解析逻辑"""
        try:
            mid = card.xpath('@mid').extract_first() or ""
            if not mid:
                return None
            
            card_feed = card.xpath('.//div[@class="card-feed"]')
            if not card_feed:
                card_feed = card
            else:
                card_feed = card_feed[0]
            
            avator = card_feed.xpath('.//div[@class="avator"]//a/@href').extract_first() or ""
            user_id = ""
            if avator:
                user_id_match = re.search(r'/u/(\d+)', avator)
                if user_id_match:
                    user_id = user_id_match[1]
                else:
                    user_id_match = re.search(r'/(\d+)/profile', avator)
                    if user_id_match:
                        user_id = user_id_match[1]
            
            name_node = card_feed.xpath('.//a[@class="name"]')
            screen_name = ""
            if name_node:
                name_node = name_node[0]
                screen_name = name_node.xpath('@nick-name').extract_first() or ""
                if not screen_name:
                    screen_name = name_node.xpath('string(.)').extract_first() or ""
                screen_name = screen_name.strip()
                
                if not user_id:
                    usercard = name_node.xpath('@usercard').extract_first() or ""
                    if usercard:
                        user_id_match = re.search(r'id=(\d+)', usercard)
                        if user_id_match:
                            user_id = user_id_match[1]
                
                if not user_id:
                    href = name_node.xpath('@href').extract_first() or ""
                    if href:
                        user_id_match = re.search(r'/u/(\d+)', href)
                        if user_id_match:
                            user_id = user_id_match[1]
                        else:
                            user_id_match = re.search(r'/(\d+)', href)
                            if user_id_match:
                                user_id = user_id_match[1]
            
            content_node = card_feed.xpath('.//p[@node-type="feed_list_content"]')
            if not content_node:
                content_node = card_feed.xpath('.//p[@class="txt"]')
            
            text = ""
            if content_node:
                text = content_node[0].xpath('string(.)').extract_first() or ""
                text = clean_html_tags(text)
            
            if not text:
                return None
            
            bid = ""
            from_href = card.xpath('.//div[@class="from"]/a[1]/@href').extract_first() or ""
            if from_href:
                bid = from_href.split('/')[-1].split('?')[0]
            
            topics = ",".join(extract_topics(text))
            at_users = ",".join(extract_mentions(text))
            
            action_data_attr = card.xpath('.//a[@action-type="feed_list_like"]/@action-data').extract_first() or ""
            reposts_count = 0
            comments_count = 0
            attitudes_count = 0
            
            action_li_nodes = card.xpath('.//ul[@class="clearfix"]/li')
            if not action_li_nodes:
                action_li_nodes = card.xpath('.//div[@class="card-act"]/ul/li')
            
            for li in action_li_nodes:
                li_text = li.xpath('string(.)').extract_first() or ""
                li_text = li_text.strip()
                action_type = li.xpath('.//a/@action-type').extract_first() or ""
                
                if action_type == 'feed_list_forward' or '转发' in li_text:
                    match = re.search(r'\d+', li_text)
                    reposts_count = int(match.group()) if match else 0
                elif action_type == 'feed_list_comment' or '评论' in li_text:
                    match = re.search(r'\d+', li_text)
                    comments_count = int(match.group()) if match else 0
                elif action_type == 'feed_list_like' or ('赞' in li_text and '转发' not in li_text and '评论' not in li_text):
                    match = re.search(r'\d+', li_text)
                    attitudes_count = int(match.group()) if match else 0
            
            from_node = card.xpath('.//div[@class="from"]')
            created_at = ""
            source = ""
            ip = ""
            if from_node:
                from_links = from_node.xpath('.//a')
                
                ip_node = from_node.xpath('.//span[@class="region"]/text()')
                if ip_node:
                    ip = ip_node.extract_first() or ""
                    ip = ip.replace("发布于 ", "").strip()
                
                if not ip:
                    ip_node = from_node.xpath('.//a[@action-type="app_detail"]/text()')
                    if ip_node:
                        ip = ip_node.extract_first() or ""
                        ip = ip.strip()
                
                if not ip:
                    from_text = from_node.xpath('string(.)').extract_first() or ""
                    ip_match = re.search(r'发布于\s*(.+?)(?:\s|$)', from_text)
                    if ip_match:
                        ip = ip_match.group(1).strip()
                
                if from_links:
                    first_link = from_links[0]
                    created_at = first_link.xpath('string(.)').extract_first() or ""
                    created_at = created_at.strip()
                    created_at = standardize_date(created_at)
                    
                    if len(from_links) > 1:
                        source = from_links[1].xpath('string(.)').extract_first() or ""
                        source = source.strip()
            
            pics = ""
            pic_nodes = card.xpath('.//li[@class="WB_pic"]//img/@src')
            if not pic_nodes:
                pic_nodes = card.xpath('.//div[@class="media media-piclist"]//img/@src')
            if pic_nodes:
                pics = ",".join(pic_nodes.extract())
            
            video_url = ""
            video_node = card.xpath('.//div[@class="media media-video"]//a/@href')
            if video_node:
                video_url = video_node.extract_first() or ""
            
            location = ""
            location_node = card.xpath('.//a[@action-type="app_detail"]')
            if location_node:
                location = location_node.xpath('string(.)').extract_first() or ""
            
            retweet_id = ""
            retweet_sel = card.xpath('.//div[@class="card-comment"]')
            if retweet_sel:
                retweet_action_data = retweet_sel[0].xpath('.//a[@action-type="feed_list_like"]/@action-data').extract_first() or ""
                if retweet_action_data:
                    retweet_id_match = re.search(r'bid=(\w+)', retweet_action_data)
                    if retweet_id_match:
                        retweet_id = retweet_id_match[1]
                
                if not retweet_id:
                    retweet_from_href = retweet_sel[0].xpath('.//p[@class="from"]/a/@href').extract_first() or ""
                    if retweet_from_href:
                        retweet_id = retweet_from_href.split('/')[-1].split('?')[0]
            
            if not ip and bid:
                ip = get_ip_from_api(bid, self.config.cookie)
            
            item = WeiboItem(
                id=mid,
                bid=bid,
                user_id=user_id,
                screen_name=screen_name,
                text=text,
                location=location or ip,
                at_users=at_users,
                topics=topics,
                reposts_count=reposts_count,
                comments_count=comments_count,
                attitudes_count=attitudes_count,
                created_at=created_at,
                source=source,
                pics=pics,
                video_url=video_url,
                retweet_id=retweet_id,
                ip=ip,
            )
            
            return item
            
        except Exception as e:
            print(f"[Warning] 解析卡片失败：{e}", flush=True)
            return None

    def crawl(self) -> List[Dict[str, Any]]:
        """执行爬取任务"""
        all_results = []
        
        for keyword in self.config.keywords:
            print(f"\n[Search] 开始搜索关键词：{keyword}", flush=True)
            
            page = 1
            while True:
                if self.config.limit_result > 0 and self.result_count >= self.config.limit_result:
                    break
                
                items = self.search(keyword, page)
                
                if not items:
                    print(f"[Search] 第 {page} 页无数据，停止", flush=True)
                    break
                
                all_results.extend([asdict(item) for item in items])
                print(f"[Search] 第 {page} 页获取 {len(items)} 条微博", flush=True)
                
                page += 1
        
        print(f"\n[Search] 共获取 {len(all_results)} 条微博", flush=True)
        return all_results


def save_to_csv(results: List[Dict], output_path: str):
    """保存结果到 CSV"""
    if not results:
        return
    
    os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
    
    fieldnames = [
        "id", "bid", "user_id", "screen_name", "text", "article_url",
        "location", "at_users", "topics", "reposts_count", "comments_count",
        "attitudes_count", "created_at", "source", "pics", "video_url",
        "retweet_id", "ip", "user_authentication", "vip_type", "vip_level"
    ]
    
    with open(output_path, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for item in results:
            writer.writerow(item)
    
    print(f"[Search] 数据已保存到：{output_path}", flush=True)


def run_search(config: SearchConfig) -> List[Dict[str, Any]]:
    """运行搜索的便捷函数 - 只返回结果，不保存文件"""
    searcher = WeiboSearcher(config)
    results = searcher.crawl()
    return results
