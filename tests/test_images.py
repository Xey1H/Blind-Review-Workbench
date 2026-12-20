import os
import tempfile
import base64
import io
import json
import struct
import unittest
import zipfile
from unittest.mock import patch
os.environ['BIOREVIEW_DATA']=tempfile.mkdtemp(prefix='images-')
from fastapi.testclient import TestClient
from backend.main import app

PNG=base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=')
JPEG=base64.b64decode(
    '/9j/4AAQSkZJRgABAQAAAQABAAD/2wBDAAgGBgcGBQgHBwcJCQgKDBQNDAsLDBkSEw8UHRofHh0aHBwgJC4nICIsIxwcKDcpLDAxNDQ0Hyc5PTgyPC4zNDL/'
    'wgALCAABAAEBAREA/8QAFAABAAAAAAAAAAAAAAAAAAAAAP/aAAgBAQAAAAF//8QAFBABAAAAAAAAAAAAAAAAAAAAAP/aAAgBAQABBQJ//8QAFBABAAAAAAAAAAAAAAAA'
    'AAAAAP/aAAgBAQAGPwJ//8QAFBABAAAAAAAAAAAAAAAAAAAAAP/aAAgBAQABPyF//9oACAEBAAAAEH//xAAUEAEAAAAAAAAAAAAAAAAAAAAA/9oACAEBAAE/EH//2Q==')
WEBP=base64.b64decode('UklGRh4AAABXRUJQVlA4TBEAAAAvAAAAAAdQwAIWsP+BiOh/AAA=')

def jpeg_segment(marker,data):
    return bytes([0xff,marker])+struct.pack('>H',len(data)+2)+data

def webp_chunk(tag,data):
    return struct.pack('<4sI',tag,len(data))+data+b'\0'*(len(data)%2)

def webp_file(chunks):
    return b'RIFF'+struct.pack('<I',len(chunks)+4)+b'WEBP'+chunks

def image_zip(entries):
    stream=io.BytesIO()
    with zipfile.ZipFile(stream,'w',zipfile.ZIP_DEFLATED) as archive:
        for name,data in entries:
            archive.writestr(name,data)
    return stream.getvalue()

class Images(unittest.TestCase):
    def setUp(self):
        self.client=TestClient(app)

    def import_tasks(self,rows):
        base='/api/projects/'+self.client.post('/api/projects',json={'name':'Images','reviewer_id':'reader'}).raise_for_status().json()['id']
        preview=self.client.post(base+'/preview',files={'file':('cases.json',json.dumps(rows).encode())}).raise_for_status().json()
        self.client.post(base+'/import',json={'token':preview['token'],'mapping':preview['mapping']}).raise_for_status()
        return base

    def test_metadata(self):
        base='/api/projects/'+self.client.post('/api/demo/clinical').raise_for_status().json()['id']
        row=self.client.get(base+'/tasks').json()[0]
        endpoint=base+'/tasks/'+row['id']+'/images'
        exif=jpeg_segment(0xe1,b'Exif\0\0patient-name')
        xmp=jpeg_segment(0xe1,b'http://ns.adobe.com/xap/1.0/\0patient-xmp')
        icc=jpeg_segment(0xe2,b'ICC_PROFILE\0private')
        iptc=jpeg_segment(0xed,b'Photoshop 3.0\0private')
        comment=jpeg_segment(0xfe,b'private comment')
        # Include a metadata segment after progressive scan data as well.
        jpeg=JPEG[:2]+exif+xmp+icc+iptc+JPEG[2:-2]+comment+JPEG[-2:]
        vp8x=webp_chunk(b'VP8X',b'\x0c'+b'\0'*9)
        webp=webp_file(vp8x+WEBP[12:]+webp_chunk(b'EXIF',b'private exif')+webp_chunk(b'XMP ',b'private xmp'))
        cleaned_webp=webp_file(webp_chunk(b'VP8X',b'\0'*10)+WEBP[12:])
        for filename,data,expected,ext,media_type in (
            ('private.jpeg',jpeg,JPEG,'jpg','image/jpeg'),
            ('private.webp',webp,cleaned_webp,'webp','image/webp'),
        ):
            with self.subTest(filename=filename):
                name=self.client.post(endpoint,files={'file':(filename,data)}).raise_for_status().json()[-1]
                self.assertTrue(name.endswith('.'+ext))
                response=self.client.get(endpoint+'/'+name).raise_for_status()
                self.assertEqual(response.headers['content-type'],media_type)
                self.assertEqual(response.content,expected)
        oversized=bytearray(JPEG)
        struct.pack_into('>HH',oversized,JPEG.index(b'\xff\xc2')+5,10000,10000)
        for filename,data in [('bad.jpg',JPEG[:-2]),('huge.jpg',oversized),('bad.webp',WEBP[:-1])]:
            self.assertEqual(self.client.post(endpoint,files={'file':(filename,bytes(data))}).status_code,422)

    def test_assignment(self):
        client=self.client
        base='/api/projects/'+client.post('/api/demo/clinical').json()['id']
        row=client.get(base+'/tasks').json()[0]
        endpoint=base+'/tasks/'+row['id']+'/images'
        self.assertEqual(client.post(endpoint,files={'file':('x.png',b'invalid')}).status_code,422)
        expected={}
        for ext,data in [('png',PNG),('jpg',JPEG),('webp',WEBP)]:
            name=client.post(endpoint,files={'file':('private.'+ext,data)}).raise_for_status().json()[-1]
            expected[name]=data
            self.assertEqual(client.get(endpoint+'/'+name).content,data)
        backup=client.get(base+'/backup').raise_for_status().content
        packet=client.post(base+'/assign',json={'reviewer':'reader'}).raise_for_status().content
        for filename,archive in [('test.brtask',packet),('test.bioreview',backup)]:
            restored=client.post('/api/restore',files={'file':(filename,archive)}).raise_for_status().json()
            root='/api/projects/'+restored['id']+'/tasks'
            target=client.get(root).json()[0]
            self.assertEqual(set(target['images']),set(expected))
            for name,data in expected.items():
                self.assertEqual(client.get(root+'/'+target['id']+'/images/'+name).content,data)
                self.assertEqual(client.get(root+'/'+row['id']+'/images/'+name).status_code,404)

    def test_zip_matching(self):
        rows=[dict(sample_id=sid,question='Q',response='A',response_id=rid,**raw) for sid,rid,raw in [
            ('S001','a',{}),('S001','b',{}),('S001_1','a',{}),
            ('S002','a',{'images':'scan.jpeg; path/detail.webp, bare'}),
            ('S003','a',{'影像':'S001.png'}),
            ('S004','a',{'image_file':'other/detail.webp'}),
        ]]
        base=self.import_tasks(rows)
        archive=image_zip([
            ('S001.jpg',JPEG[:2]+jpeg_segment(0xe1,b'Exif\0\0private')+JPEG[2:]),
            ('S001_1.png',PNG),('S001-2.webp',WEBP),('S001 extra.jpg',JPEG),
            ('nested/scan.jpeg',JPEG),('path/detail.webp',WEBP),('bare.PNG',PNG),('S001.png',PNG),
            ('other/detail.webp',WEBP),
            ('orphan.png',PNG),('S001_bad.png',b'bad'),('readme.txt',b'text'),
            ('__MACOSX/S001_hidden.png',PNG),('../S001_traversal.png',PNG),('..\\S001_escape.png',PNG),
            ('/S001_absolute.png',PNG),('C:/S001_drive.png',PNG),('S001_folder.png/',b''),
        ])
        result=self.client.post(base+'/images-zip',files={'file':('cases.zip',archive)}).raise_for_status().json()
        self.assertEqual(result,{'matched_tasks':6,'attached_images':9,'unmatched':['orphan.png','S001_bad.png']})
        tasks=self.client.get(base+'/tasks').raise_for_status().json()
        expected={'S001':[JPEG,WEBP,JPEG],'S001_1':[PNG],'S002':[JPEG,WEBP,PNG],'S003':[PNG],'S004':[WEBP]}
        for row in tasks:
            actual=[self.client.get(base+'/tasks/'+row['id']+'/images/'+name).raise_for_status().content for name in row['images']]
            self.assertEqual(actual,expected[row['sample_id']])
        stored=self.client.get(base).raise_for_status().json()['case_images']
        self.assertEqual(len(stored),9)
        self.assertEqual(set(stored),{name for row in tasks for name in row['images']})

    def test_zip_limits_and_locked(self):
        base=self.import_tasks([dict(sample_id='S001',question='Q',response='A')])
        endpoint=base+'/images-zip'
        archive=image_zip([(f'S001_{i}.png',PNG) for i in range(17)])
        self.assertEqual(self.client.post(endpoint,files={'file':('bad.zip',b'bad')}).status_code,422)
        too_many=image_zip([(f'S001_{i}.png',PNG) for i in range(501)])
        self.assertEqual(self.client.post(endpoint,files={'file':('many.zip',too_many)}).status_code,413)
        with patch('backend.case_images.ZIP_LIMIT',len(archive)-1):
            self.assertEqual(self.client.post(endpoint,files={'file':('large.zip',archive)}).status_code,413)
        expanded=image_zip([('S001.png',PNG+b'\0'*4096)])
        with patch('backend.case_images.ZIP_LIMIT',1024):
            self.assertEqual(self.client.post(endpoint,files={'file':('expanded.zip',expanded)}).status_code,413)
        result=self.client.post(endpoint,files={'file':('cases.zip',archive)}).raise_for_status().json()
        self.assertEqual(result,{'matched_tasks':1,'attached_images':16,'unmatched':['S001_16.png']})
        rows=self.client.get(base+'/tasks').raise_for_status().json()
        self.assertEqual(len(rows[0]['images']),16)
        self.client.post(base+'/assign',json={'reviewer':'reader'}).raise_for_status()
        self.assertEqual(self.client.post(endpoint,files={'file':('cases.zip',archive)}).status_code,409)
