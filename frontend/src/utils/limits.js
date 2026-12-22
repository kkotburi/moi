// 입력값 상한 (백엔드 backend/common/limits.py 와 맞춤)
export const MAX_AMOUNT = 100000000
export const MAX_MEMBERS = 500
export const MAX_CHALLENGE_DAYS = 366
export const MAX_POST_LENGTH = 2000 // 게시판 글 본문
export const MAX_POST_IMAGES = 10 // 게시판 글 하나의 사진 (12/22)
export const MAX_IMAGE_BYTES = 5 * 1024 * 1024 // 사진 한 장 (프로필·게시판 공통, 백엔드 common/images.py)
export const MAX_DESCRIPTION_LENGTH = 2000 // 챌린지 설명 (12/19 회의, 백엔드 common/limits.py 와 같게)
export const MAX_TARGET_COUNT = 100 // 챌린지 목표 횟수
// 새 아이디에 쓸 수 있는 글자 (백엔드 accounts/validators.py)
export const USERNAME_RULE = /^[A-Za-z0-9@.+_-]+$/
export const USERNAME_MESSAGE = '아이디는 영문, 숫자와 @ . + - _ 만 쓸 수 있어요.'
