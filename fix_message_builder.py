import datetime
from typing import Optional

SOH = '\x01'

BEGIN_STRING = '8=FIX.4.2'

def calculate_body_length(msg_body: str) -> int:
    return len(msg_body.encode('ascii'))

def calculate_checksum(msg: str) -> str:
    total = sum(bytearray(msg.encode('ascii')))
    return f'{total % 256:03}'

def get_sending_time() -> str:
    return datetime.datetime.utcnow().strftime('%Y%m%d-%H:%M:%S.%f')[:-3]

def build_new_order_single(
    sender_comp_id: str,
    target_comp_id: str,
    msg_seq_num: int,
    cl_ord_id: str,
    symbol: str,
    side: str,
    order_qty: int,
    ord_type: str,
    price: Optional[float] = None,
    time_in_force: str = '0',
) -> str:
    tags = [
        f'35=D',
        f'49={sender_comp_id}',
        f'56={target_comp_id}',
        f'34={msg_seq_num}',
        f'52={get_sending_time()}',
        f'11={cl_ord_id}',
        '21=1',
        f'55={symbol}',
        f'54={side}',
        f'38={order_qty}',
        f'40={ord_type}',
    ]
    if price is not None:
        tags.append(f'44={price:.2f}')
    tags.append(f'59={time_in_force}')
    
    body = SOH.join(tags) + SOH
    
    body_length = calculate_body_length(body)
    header = f'{BEGIN_STRING}{SOH}9={body_length}{SOH}'
    
    msg_wo_checksum = header + body
    checksum = calculate_checksum(msg_wo_checksum)
    full_msg = f'{msg_wo_checksum}10={checksum}{SOH}'
    return full_msg

def build_execution_report(
    sender_comp_id: str,
    target_comp_id: str,
    msg_seq_num: int,
    order_id: str,
    cl_ord_id: str,
    exec_id: str,
    exec_type: str,
    ord_status: str,
    symbol: str,
    side: str,
    leaves_qty: int,
    cum_qty: int,
    avg_px: float,
    text: Optional[str] = None,
) -> str:
    tags = [
        '35=8',
        f'49={sender_comp_id}',
        f'56={target_comp_id}',
        f'34={msg_seq_num}',
        f'52={get_sending_time()}',
        f'37={order_id}',
        f'11={cl_ord_id}',
        f'17={exec_id}',
        f'150={exec_type}',
        f'39={ord_status}',
        f'55={symbol}',
        f'54={side}',
        f'151={leaves_qty}',
        f'14={cum_qty}',
        f'6={avg_px:.2f}',
    ]
    if text:
        tags.append(f'58={text}')
    body = SOH.join(tags) + SOH
    body_length = calculate_body_length(body)
    header = f'{BEGIN_STRING}{SOH}9={body_length}{SOH}'
    msg_wo_checksum = header + body
    checksum = calculate_checksum(msg_wo_checksum)
    return f'{msg_wo_checksum}10={checksum}{SOH}'

def build_cancel_request(
    sender_comp_id: str,
    target_comp_id: str,
    msg_seq_num: int,
    orig_cl_ord_id: str,
    cl_ord_id: str,
    symbol: str,
    side: str,
) -> str:
    tags = [
        '35=F',
        f'49={sender_comp_id}',
        f'56={target_comp_id}',
        f'34={msg_seq_num}',
        f'52={get_sending_time()}',
        f'41={orig_cl_ord_id}',
        f'11={cl_ord_id}',
        f'55={symbol}',
        f'54={side}',
    ]
    body = SOH.join(tags) + SOH
    body_length = calculate_body_length(body)
    header = f'{BEGIN_STRING}{SOH}9={body_length}{SOH}'
    msg_wo_checksum = header + body
    checksum = calculate_checksum(msg_wo_checksum)
    return f'{msg_wo_checksum}10={checksum}{SOH}'

def build_replace_request(
    sender_comp_id: str,
    target_comp_id: str,
    msg_seq_num: int,
    orig_cl_ord_id: str,
    cl_ord_id: str,
    symbol: str,
    side: str,
    order_qty: int,
    price: Optional[float] = None,
) -> str:
    tags = [
        '35=G',
        f'49={sender_comp_id}',
        f'56={target_comp_id}',
        f'34={msg_seq_num}',
        f'52={get_sending_time()}',
        f'41={orig_cl_ord_id}',
        f'11={cl_ord_id}',
        f'55={symbol}',
        f'54={side}',
        f'38={order_qty}',
    ]
    if price is not None:
        tags.append(f'44={price:.2f}')
    body = SOH.join(tags) + SOH
    body_length = calculate_body_length(body)
    header = f'{BEGIN_STRING}{SOH}9={body_length}{SOH}'
    msg_wo_checksum = header + body
    checksum = calculate_checksum(msg_wo_checksum)
    return f'{msg_wo_checksum}10={checksum}{SOH}'

if __name__ == '__main__':
    msg = build_new_order_single(
        sender_comp_id='CLIENT12',
        target_comp_id='BROKER12',
        msg_seq_num=2,
        cl_ord_id='12345',
        symbol='GOOG',
        side='1',
        order_qty=100,
        ord_type='2',
        price=2800.00,
    )
    print(msg.replace(SOH, '|')) 