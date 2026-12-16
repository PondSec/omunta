"""A deliberately INSECURE Merkle storage experiment. Never grants resources.
Valid retrievability proofs do not establish persistent allocation or separate owners.
"""
from hashlib import sha3_256, shake_256
from .codec import require, integer, hexstr
BLOCK_SIZE=4096

def block(seed,index):
    require(hexstr(seed,32) and integer(index,0,65535),'invalid generator input')
    return shake_256(b'OMUNTA/v14/cheap-block\0'+bytes.fromhex(seed)+index.to_bytes(4,'big')).digest(BLOCK_SIZE)

def leaf(index, data):
    require(integer(index,0,65535) and type(data) is bytes and len(data)==BLOCK_SIZE,'invalid block')
    return sha3_256(b'\x00'+index.to_bytes(4,'big')+data).digest()

def parent(a,b):
    return sha3_256(b'\x01'+a+b).digest()

def tree(size, read):
    require(integer(size,2,65536) and size&(size-1)==0,'power-of-two block count required')
    rows=[tuple(leaf(i,read(i)) for i in range(size))]
    while len(rows[-1])>1:
        row=rows[-1]; rows.append(tuple(parent(row[i],row[i+1]) for i in range(0,len(row),2)))
    return tuple(rows)

def challenges(seed,root,size,count):
    require(hexstr(seed,32) and type(root) is bytes and len(root)==32,'invalid challenge')
    require(integer(size,2,65536) and size&(size-1)==0 and integer(count,1,size),'invalid sample size')
    return tuple(sorted(range(size),key=lambda i:(sha3_256(b'OMUNTA/v14/challenge\0'+bytes.fromhex(seed)+root+i.to_bytes(4,'big')).digest(),i))[:count])

def open_block(rows,index,read):
    require(integer(index,0,len(rows[0])-1),'index out of range')
    cursor=index; path=[]
    for row in rows[:-1]:
        path.append(row[cursor^1]); cursor//=2
    return index,read(index),tuple(path)

def verify(root,size,expected,opening):
    try:
        require(type(root) is bytes and len(root)==32 and integer(size,2,65536) and size&(size-1)==0,'invalid commitment')
        i,data,path=opening
        require(integer(i,0,size-1) and i==expected and type(path) is tuple and len(path)==size.bit_length()-1,'invalid opening')
        h=leaf(i,data)
        for sibling in path:
            require(type(sibling) is bytes and len(sibling)==32,'invalid sibling')
            h=parent(sibling,h) if i&1 else parent(h,sibling); i//=2
        return h==root
    except (ValueError,TypeError,IndexError):
        return False
