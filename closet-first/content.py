"""화면에 쓰는 옷 종류, 질문, 관리 문구. 문구와 질문은 여기에서만 고친다."""
import os

# 공개 주소. GitHub 에서 자동으로 올릴 때는 환경변수로 들어온다. 직접 올릴 때는 이 기본값을 고친다.
SITE_URL = os.environ.get("SITE_URL") or "http://localhost:8123"

# checks: 답변에 나온 살펴볼 점. (화면 문구, 답변에서 찾을 낱말)
# 낱말을 바꾸면 걸린 문장을 꼭 읽어 본다. '울'만 찾으면 '어울립니다', '링서울'까지 걸린다.
DOWN = [("충전재 종류", r"충전재|구스|거위|오리털|솜털|다운(?!로드|타운)"), ("필파워", r"필파워|\bFP\b")]
WOOL = ("소재와 혼용률", r"혼용률|혼방|캐시미어|메리노|(?<![가-힣])울(?![가-힣])|(?<![가-힣])울(?=이나|과 |은 |을 )")
SHOULDER = ("어깨와 소매", r"어깨|소매")
KINDS = {
    "padding-heavy": {
        "garment": "padding", "label": "헤비 패딩", "pick": "두꺼운 것",
        "questions": ["fashion-outerwear-best-general-2"],
        "checks": DOWN + [("기장(숏, 롱)", r"기장|롱패딩|숏패딩|롱\s?다운"), ("바람을 막는 겉감", r"방풍|바람을 막|바람막|윈드")],
        "sample": "검정 롱패딩"},
    "padding-light": {
        "garment": "padding", "label": "경량 패딩", "pick": "얇은 것",
        "questions": ["fashion-outerwear-best-padding"],
        "checks": DOWN + [("무게", r"무게(?!감)|가벼|가볍"), ("겉옷 안에 겹쳐 입을 수 있는지", r"(?<![가-힣])이너|겹쳐|레이어")],
        "sample": "남색 경량 패딩"},
    "coat": {
        "garment": "coat", "label": "울코트", "pick": "울코트",
        "questions": ["fashion-outerwear-best-coat"],
        "checks": [("울 함량과 혼방 비율", r"(?<![가-힣])울 ?\d|% ?울|혼방|함량"), ("핏", r"핏|실루엣"),
                   ("기장과 트임", r"기장|트임"), ("보풀과 구김", r"보풀|구김")],
        "sample": "회색 울코트"},
    "knit-sweater": {
        "garment": "knit", "label": "스웨터", "pick": "스웨터",
        "questions": ["knitwear-sweater-brands", "fashion-casual-best-general-4"],
        "checks": [WOOL, ("짜임이 촘촘한지", r"짜임|짜여|게이지|편직|촘촘"),
                   ("보풀", r"보풀")],
        "sample": "네이비 니트"},
    "knit-cardigan": {
        "garment": "knit", "label": "가디건", "pick": "가디건",
        "questions": ["womens-cardigan-brands", "neat-mens-cardigans"],
        "checks": [WOOL, ("핏과 기장", r"핏|기장|실루엣"),
                   ("세탁 방법", r"세탁|워셔블")],
        "sample": "베이지 가디건"},
    "suit-once": {
        "garment": "suit", "label": "면접·행사 정장", "pick": "한두 번 입을 것", "once": True,
        "questions": ["fashion-suits-best-general-5"],
        "checks": [SHOULDER, ("수선", r"수선"),
                   ("빌리는 방법", r"대여"), ("색", r"네이비|차콜|그레이|남색")],
        "sample": "남색 정장"},
    "suit-work": {
        "garment": "suit", "label": "출근용 정장", "pick": "자주 입을 것",
        "questions": ["fashion-suits-best-general", "fashion-suits-best-general-4"],
        "checks": [SHOULDER, ("수선", r"수선"),
                   ("구김과 신축성", r"구김|스판|신축|스트레치")],
        "sample": "검정 정장"},
}
GARMENTS = {"padding": "패딩", "coat": "코트", "knit": "니트", "suit": "정장"}
# 판정이 세탁·대여일 때 보여 줄 질문
WASH_QUESTIONS = ["home-laundry-best-general-2", "home-laundry-best-general"]
RENT_QUESTIONS = ["suit-rental-services"]

# 판정 이유에 쓰는 사실. 질문 하나의 답변에서 낱말이 나온 답변 수를 센다.
PILL_QUESTION = "fashion-casual-best-general-4"
FACTS = {
    "fashion-suits-best-general-5": {"rent": r"대여|빌리|빌려"},
    PILL_QUESTION: {"pill": r"보풀[^.\n]{0,20}(?:수는 없|것은 아니)|어떤 소재[^.\n]{0,6}보풀"},
    "home-laundry-best-general-2": {"repair": r"수선"},
}

# 케어라벨이 항상 먼저다. 코트와 정장은 형태가 망가질 수 있어 집에서 빠는 방법을 권하지 않는다.
WASH = {
    "padding": ["케어라벨에서 물세탁이 되는지 먼저 확인합니다.",
                "물세탁이 되면 지퍼를 잠그고 중성세제로 단독 세탁합니다.",
                "속까지 완전히 말리면서 두드려 뭉친 충전재를 풉니다."],
    "coat": ["케어라벨에 물세탁 금지 표시가 있으면 세탁소에 맡깁니다.",
             "맡기기 전에 솔로 먼지를 털고 얼룩 위치를 표시해 둡니다.",
             "찾아온 뒤 비닐을 벗기고 바람이 통하는 곳에 겁니다."],
    "knit": ["케어라벨을 확인합니다. 울·캐시미어는 중성세제로 30℃ 이하에서 비비지 않고 빱니다.",
             "비틀어 짜지 말고 수건으로 눌러 물기를 뺍니다.",
             "눕혀서 그늘에 말리고, 걸지 말고 접어 둡니다."],
    "suit": ["케어라벨에 물세탁 금지 표시가 있으면 세탁소에 맡깁니다.",
             "색이 달라지지 않게 재킷과 바지를 함께 맡깁니다.",
             "입을 날짜를 말하고 찾는 날을 정합니다."],
}

# 432편을 낱말로 찾고 걸린 문장을 읽어 확인한 결과. 새 주를 받아도 저절로 바뀌지 않는다.
FINDING = {"week": "2026-12-27", "answers": 432, "questions": 72, "own_first": 0,
           "rent": 4, "rent_answers": 6}
