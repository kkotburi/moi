"""입력값 상한 (화면의 max 속성과 맞춤: frontend/src/utils/limits.js)"""
MAX_AMOUNT = 100_000_000  # 금액 한 건 최대 1억 원
MAX_MEMBERS = 500  # 챌린지 정원 최대
MAX_CHALLENGE_DAYS = 366  # 챌린지 기간 최대
MAX_DESCRIPTION_LENGTH = 2_000  # 챌린지 설명 최대 (12/19 회의)
MAX_TARGET_COUNT = 100  # 챌린지 목표 횟수 최대 (하루·일주일·기간 전체 공통)
MAX_POST_LENGTH = 2_000  # 게시글 본문 최대 (모임 글·비공개 메모 공통, 권장안: 팀 확인 필요)
MAX_POST_IMAGES = 10  # 게시글 한 개의 사진 최대 (12/22)
