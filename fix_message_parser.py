from typing import Dict, Tuple

SOH = '\x01'

TAG_DICT = {
    '8': 'BeginString',
    '9': 'BodyLength',
    '35': 'MsgType',
    '49': 'SenderCompID',
    '56': 'TargetCompID',
    '34': 'MsgSeqNum',
    '52': 'SendingTime',
    '11': 'ClOrdID',
    '21': 'HandlInst',
    '55': 'Symbol',
    '54': 'Side',
    '38': 'OrderQty',
    '40': 'OrdType',
    '44': 'Price',
    '59': 'TimeInForce',
    '10': 'CheckSum',
    '39': 'OrdStatus',
}

def parse_fix_message(msg: str) -> Dict[str, str]:
    fields = msg.strip().split(SOH)
    tag_values = {}
    for field in fields:
        if '=' in field:
            tag, value = field.split('=', 1)
            tag_values[tag] = value
    return tag_values

def validate_checksum(msg: str) -> bool:
    idx = msg.rfind(f'{SOH}10=')
    if idx == -1:
        return False
    msg_wo_checksum = msg[:idx+1]
    given_checksum = msg[idx+4:].split(SOH)[0]
    total = sum(bytearray(msg_wo_checksum.encode('ascii')))
    expected_checksum = f'{total % 256:03}'
    return given_checksum == expected_checksum

def check_required_fields(parsed: Dict[str, str], required_tags: Tuple[str, ...]) -> bool:
    return all(tag in parsed for tag in required_tags)

def translate_tags(parsed: Dict[str, str]) -> Dict[str, str]:
    return {TAG_DICT.get(tag, tag): value for tag, value in parsed.items()}

if __name__ == '__main__':
    raw = '8=FIX.4.2|9=176|35=D|49=CLIENT12|56=BROKER12|34=2|52=20250718-14:03:54.000|11=12345|21=1|55=GOOG|54=1|38=100|40=2|44=2800.00|59=0|10=185|'
    msg = raw.replace('|', SOH)
    parsed = parse_fix_message(msg)
    print('Parsed:', parsed)
    print('Checksum valid:', validate_checksum(msg))
    print('Required fields present:', check_required_fields(parsed, ('8','9','35','49','56','34','52','10')))
    print('Translated:', translate_tags(parsed)) 