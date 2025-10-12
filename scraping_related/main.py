import scrapy
from scrapy.crawler import CrawlerProcess
from scrapy.spidermiddlewares.httperror import HttpError
from twisted.internet.error import DNSLookupError, TimeoutError
from pathlib import Path
from scrapy import signals
from utils import get_filename, get_unfetched_urls, save_logs
import re
import random

# Constants definition
FILE_PATH = "../Medicines-Output.xlsx"
OUTPUT_FILE = "Medicines-Output-Updated.xlsx"
LOG_FILE = "output/log.csv"

OUTPUT_DIR = Path("output")
PDF_DIR = OUTPUT_DIR / "pdf"
HTML_DIR = OUTPUT_DIR / "html"

# Create storage directories
for d in [PDF_DIR, HTML_DIR]:
    d.mkdir(parents=True, exist_ok=True)

class RandomUserAgentMiddleware:
    """Middleware to rotate User-Agents"""
    
    def __init__(self, user_agents):
        self.user_agents = user_agents

    @classmethod
    def from_crawler(cls, crawler):
        user_agents = crawler.settings.get('USER_AGENTS', [])
        middleware = cls(user_agents)
        crawler.signals.connect(middleware.spider_opened, signal=signals.spider_opened)
        return middleware

    def spider_opened(self, spider):
        spider.logger.info('RandomUserAgentMiddleware enabled')

    def process_request(self, request, spider):
        if self.user_agents:
            request.headers['User-Agent'] = random.choice(self.user_agents)

class ImprovedEparSpider(scrapy.Spider):
    name = 'improved_epar'
    
    custom_settings = {
        'CONCURRENT_REQUESTS': 1,
        'DOWNLOAD_DELAY': 3,
        'RANDOMIZE_DOWNLOAD_DELAY': True,
        'COOKIES_ENABLED': False,
        'DOWNLOAD_TIMEOUT': 60,
        'RETRY_ENABLED': True,
        'RETRY_TIMES': 5,
        'RETRY_HTTP_CODES': [409, 429, 500, 502, 503, 504],
        'USER_AGENTS': [
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
            'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)',
            'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36'
        ],
        'DOWNLOADER_MIDDLEWARES': {
            'scrapy.downloadermiddlewares.useragent.UserAgentMiddleware': None,
            '__main__.RandomUserAgentMiddleware': 400,
            'scrapy.downloadermiddlewares.retry.RetryMiddleware': 500,
        }
    }

    def __init__(self, *args, **kwargs):
        super(ImprovedEparSpider, self).__init__(*args, **kwargs)
        self.start_urls = get_unfetched_urls(FILE_PATH, LOG_FILE)
        self.failed_urls = set()

    def start_requests(self):
        """Customize request generation with better error handling"""
        for url in self.start_urls:
            yield scrapy.Request(
                url=url,
                callback=self.parse,
                errback=self.handle_error,
                dont_filter=True,
                meta={
                    'handle_httpstatus_list': [403, 404, 409, 429],
                    'max_retry_times': 5,
                    'original_url': url
                }
            )

    def parse(self, response):
        try:
            url_source = response.url
            pdf_url = None

            # Add response validation
            if response.status != 200:
                self.logger.error(f'Invalid response for {url_source}: {response.status}')
                return

            # PDF extraction with better error handling
            for href in response.css('a[href$=".pdf"]::attr(href)').getall():
                try:
                    if re.search(r'-epar.*-information', href):
                        pdf_url = response.urljoin(href)
                        break
                except re.error as e:
                    self.logger.error(f'Regex error: {e}')
                    continue

            if pdf_url:
                yield scrapy.Request(
                    pdf_url,
                    callback=self.save_pdf,
                    errback=self.handle_error,
                    meta={'url_source': url_source},
                    dont_filter=True
                )
            else:
                self.save_html(response)

        except Exception as e:
            self.logger.error(f'Error in parse: {e}')

    def save_pdf(self, response):
        """Save PDF file with error handling"""
        try:
            url_source = response.meta['url_source']
            filename = get_filename(url_source) + '.pdf'
            pdf_path = PDF_DIR / filename

            with open(pdf_path, 'wb') as f:
                f.write(response.body)

            self.logger.info(f"[PDF] Successfully saved: {pdf_path}")
            save_logs(LOG_FILE, url_source, 'pdf', pdf_path)

        except Exception as e:
            self.logger.error(f"Error saving PDF: {e}")

    def save_html(self, response):
        """Save HTML file with error handling"""
        try:
            url_source = response.url
            filename = get_filename(url_source) + '.html'
            html_path = HTML_DIR / filename

            with open(html_path, 'wb') as f:
                f.write(response.body)

            self.logger.info(f"[HTML] Successfully saved: {html_path}")
            save_logs(LOG_FILE, url_source, 'html', html_path)

        except Exception as e:
            self.logger.error(f"Error saving HTML: {e}")

    def handle_error(self, failure):
        """Handle various types of request failures"""
        if failure.check(HttpError):
            response = failure.value.response
            self.logger.error(f'HttpError on {response.url}: {response.status}')
            self.failed_urls.add(response.url)
        elif failure.check(DNSLookupError):
            request = failure.request
            self.logger.error(f'DNSLookupError on {request.url}')
            self.failed_urls.add(request.url)
        elif failure.check(TimeoutError):
            request = failure.request
            self.logger.error(f'TimeoutError on {request.url}')
            self.failed_urls.add(request.url)
        else:
            request = failure.request
            self.logger.error(f'Unknown error on {request.url}: {str(failure.value)}')
            self.failed_urls.add(request.url)


if __name__ == "__main__":
    process = CrawlerProcess(settings={
        "AUTOTHROTTLE_ENABLED": True,
        "AUTOTHROTTLE_START_DELAY": 5,
        "AUTOTHROTTLE_MAX_DELAY": 60,
        "AUTOTHROTTLE_TARGET_CONCURRENCY": 1.0,
    })

    process.crawl(ImprovedEparSpider)
    process.start()