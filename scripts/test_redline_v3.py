"""Offline tests: fixed grid, filtering, mock public API, GIF frames, and portrait replacement."""
import datetime as dt
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from PIL import Image, ImageDraw, ImageChops
import redline_v3 as r

class RedlineTests(unittest.TestCase):
    def setUp(self):
        self.today=dt.date(2026,12,29)
        self.cfg=json.loads(r.CONFIG.read_text())
    def event(self, ident, day='2026-12-29', public=True, actor='Relvixx', repo='Relvixx/project'):
        return {'id':str(ident),'public':public,'actor':{'login':actor},'repo':{'name':repo},'created_at':day+'T01:00:00Z'}
    def test_public_events(self):
        events=[self.event(1),self.event(1),self.event(2,public=False),self.event(3,actor='someone'),
                self.event(4,repo='Relvixx/Relvixx'),self.event(5,day='2026-11-29'),
                self.event(6,day='2026-11-30'),self.event(7,day='2026-12-30')]
        actual=r.aggregate_public_events(events,'Relvixx',self.today)
        self.assertEqual(len(actual),30)
        self.assertEqual(sum(actual),2)
        self.assertEqual(actual[0],1);self.assertEqual(actual[-1],1)
    def test_photo_grid_and_transform(self):
        im=Image.new('RGB',(240,370),(3,3,3));d=ImageDraw.Draw(im)
        d.rectangle((60,80,220,240),fill=(245,245,245))
        cells=r.ascii_cells(im)
        self.assertEqual((len(cells),len(cells[0])),(24,44))
        self.assertGreater(max(map(max,cells)),220)
        self.assertLess(min(map(min,cells)),20)
        self.assertNotEqual(cells,r.demo_cells())
        self.assertEqual(r.hero_frame(cells,True,0).size,(1200,440))
    def test_mock_api_and_avatar_unauthed(self):
        avatar=io.BytesIO();Image.new('RGB',(100,100),'white').save(avatar,format='PNG')
        calls=[]
        def fake_bytes(url,token=None,max_bytes=8_000_000):
            calls.append((url,token))
            if url.startswith('https://avatars.githubusercontent.com/'):return avatar.getvalue()
            if '/users/Relvixx/events/public?' in url:return json.dumps([self.event(1),self.event(2,public=False)]).encode()
            if url.endswith('/users/Relvixx'):return json.dumps({'login':'Relvixx','avatar_url':'https://avatars.githubusercontent.com/u/1?v=4'}).encode()
            if '/repos/Relvixx/' in url:
                name=url.split('/repos/')[1]
                private='OTTO' in name
                return json.dumps({'private':private,'visibility':'private' if private else 'public','full_name':name,'language':'Python','pushed_at':'2026-12-28T09:00:00Z','archived':False}).encode()
            raise AssertionError(url)
        with patch.dict('os.environ',{'GH_TOKEN':'TEST_TOKEN'}),patch.object(r,'get_bytes',side_effect=fake_bytes):
            data,photo=r.live_data(self.cfg,self.today)
        self.assertEqual(data['mode'],'live')
        self.assertEqual(sum(data['counts']),1)
        self.assertEqual(data['repos'][0]['pushed'],'2026-12-28')
        self.assertEqual(data['repos'][1]['status'],'NOT PUBLIC')
        self.assertEqual(data['repos'][1]['pushed'],'—')
        self.assertEqual(photo.size,(100,100))
        self.assertTrue(all(token is None for url,token in calls if 'avatars.githubusercontent.com' in url))
    def test_animation_assets(self):
        for p in r.OUT.glob('*.gif'):
            with self.subTest(p=p.name),Image.open(p) as f:
                self.assertGreater(f.n_frames,5)
                self.assertEqual(f.info['loop'],0)
                first=f.convert('RGB')
                f.seek(f.n_frames//2)
                middle=f.convert('RGB')
                self.assertIsNotNone(ImageChops.difference(first,middle).getbbox())
                self.assertEqual(first.size,middle.size)
                self.assertEqual(f.convert('RGBA').getpixel((0,0))[3],0)
                for k in range(f.n_frames):
                    f.seek(k)
                    self.assertEqual(f.convert('RGBA').getpixel((0,0))[3],0)
                self.assertTrue(p.with_suffix('.png').is_file())
    def test_offline_has_no_demo_counts(self):
        data=r.offline_data(self.cfg,self.today)
        self.assertIsNone(data['counts'])
        self.assertTrue(all(p['status']=='NOT SYNCED' for p in data['repos']))

if __name__=='__main__':unittest.main()
