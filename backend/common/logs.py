import logging
import re

PRIVATE_PARAMS = re.compile(r'([?&](?:lat|lng|my_price)=)[^&\s"]*')


class MaskPrivateParams(logging.Filter):
    """요청 주소에 붙은 위치·금액을 로그에 남기지 않음 (주변 절약 판매처 추천)"""

    def filter(self, record):
        if isinstance(record.args, tuple):
            record.args = tuple(
                PRIVATE_PARAMS.sub(r'\1***', arg) if isinstance(arg, str) else arg for arg in record.args)
        if isinstance(record.msg, str):
            record.msg = PRIVATE_PARAMS.sub(r'\1***', record.msg)
        return True
