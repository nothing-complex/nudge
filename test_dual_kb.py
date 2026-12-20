import json
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch, Mock
from contextlib import ExitStack
from time import monotonic, sleep

import element_dual_kb as dual
from element_hid import decode_kb
from element_layout import line, plain, ElementLayout, KB_A, KB_B
from element_workers import PanelWorkers, ModuleSession
from element_idle import PanelScreens
from test_element_layout import Host, ElementLayoutTests as _Layout
from test_element_workers import FakePanel

primary = _Layout.primary
primary_adj = _Layout.primary_adjustments
full_primary = _Layout.offset_mode
del _Layout

def report(index=0, delta=0, buttons=0):
    raw = bytearray(16)
    raw[1:4] = buttons.to_bytes(3, 'little')
    raw[4+index] = delta & 255
    return decode_kb(bytes(raw))


class PairTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.path = self.root / 'kb-pair.json'
        self.k1 = (dual.PID,'fake-one',None)
        self.k2 = (dual.PID,'fake-two',None)
        self.pair = dual.KbPair(self.path)

    def test_hotplug_and_reordered_inventory_do_not_steal(self):
        self.assertRaises(OSError,self.pair.choose,1,[self.k1])
        self.assertEqual(self.pair.choose(1,[self.k2,self.k1]),'fake-two')
        again = dual.KbPair(self.path)
        self.assertEqual(again.choose(0,[self.k1,self.k2]),'fake-one')
        self.assertRaises(OSError,again.choose,0,[self.k2])
        self.assertEqual(again.choose(1,[self.k2]),'fake-two')
        self.assertRaises(OSError,again.choose,1,[self.k1])
        self.assertNotIn('fake-', self.path.read_text())

    def test_kb_on_a_new_usb_port_takes_the_missing_slot(self):
        self.assertEqual(self.pair.choose(1,[self.k1,self.k2]),'fake-two')
        k3=(dual.PID,'fake-three',None)
        notes=[]
        again=dual.KbPair(self.path,notes.append)
        # The spare moved port: the original keeps slot 1, the new path becomes Kb 2.
        self.assertEqual(again.choose(1,[self.k1,k3]),'fake-three')
        self.assertEqual(again.choose(0,[self.k1,k3]),'fake-one')
        self.assertEqual(notes,['Kb 2 was found on a new USB port and paired again'])
        # The original moved instead: the spare never becomes Kb 1.
        k4=(dual.PID,'fake-four',None)
        self.assertEqual(again.choose(1,[k4,k3]),'fake-three')
        self.assertEqual(again.choose(0,[k4,k3]),'fake-four')
        self.assertEqual(dual.KbPair(self.path).choose(0,[k3,k4]),'fake-four')

    def test_both_on_new_ports_pair_again_and_one_unknown_waits(self):
        self.pair.choose(0,[self.k1,self.k2])
        k3,k4=(dual.PID,'fake-three',None),(dual.PID,'fake-four',None)
        again=dual.KbPair(self.path)
        # A lone unknown Kb is ambiguous: wait rather than guess its role.
        with self.assertRaisesRegex(OSError,'Windows lists 1 Element-Kb'):
            again.choose(0,[k3])
        notes=[]
        again.log=notes.append
        chosen={again.choose(0,[k3,k4]),again.choose(1,[k3,k4])}
        self.assertEqual(chosen,{'fake-three','fake-four'})
        self.assertIn('Swap panel roles',notes[0])

    def test_one_kb_seen_by_windows_says_so(self):
        with self.assertRaisesRegex(OSError,'Windows lists 1 Element-Kb'):
            self.pair.choose(1,[self.k1])
        with self.assertRaisesRegex(OSError,'Windows lists 0 Element-Kb'):
            self.pair.choose(1,[])

    def test_settings_marker_follows_the_second_session(self):
        second=Mock()
        second.sessions.return_value={}
        companion=dual.Companion.__new__(dual.Companion)
        companion.second=second
        self.assertEqual(companion.marker(),{'kb2-off'})
        second.sessions.return_value={'kb':1.0}
        self.assertEqual(companion.marker(),{'kb2'})

    def test_reject_duplicate_and_more_than_two(self):
        self.assertRaises(OSError,self.pair.choose,1,[self.k1,self.k1])
        self.assertRaises(OSError,self.pair.choose,0,[self.k1,self.k2,(dual.PID,'fake-three',None)])

    def test_profile_isolation_and_validation(self):
        src = self.root/'screens.json'
        src.write_text('{"screensaver":false}')
        with patch.object(dual,'ROOT',self.root):
            dst=dual.preview_settings(src)
            self.assertEqual(dst.read_bytes(),src.read_bytes())
            dst.write_text('{}')
            self.assertEqual(dual.preview_settings(src).read_text(),'{}')
            self.assertNotEqual(src.read_text(),'{}')
        self.assertRaises(ValueError,dual.load_banks,dst)
        self.assertEqual(dual.load_banks(dual.ROOT/'Kb2.json'),dual.DEFAULTS)

    def test_two_real_worker_loops_and_separate_oled_queues(self):
        a,b = FakePanel('kb'),FakePanel('kb')
        def deadline(fn):
            end=monotonic()+3
            while not fn() and monotonic()<end:
                sleep(.01)
            self.assertTrue(fn())
        def open_kb(pair,slot,name):
            if name!='kb':
                raise OSError('absent')
            return [a,b][slot]
        dual.save_json(self.root/'Kb2.json',dual.DEFAULTS)
        release=Mock()
        with patch.object(dual,'ROOT',self.root), patch.object(dual.KbPair,'open',open_kb), patch.object(dual,'claim_panel_display',return_value=release), ExitStack() as stack:
            w=dual.open_pair(stack,lambda *_:None)
            other=w.spare.second
            deadline(lambda: w.sessions() and other.sessions())
            self.assertEqual(set(w.sessions()),{'kb'})
            w.display('kb',0,0,line('RGB LGG'))
            deadline(lambda: not a.writes.empty() and not b.writes.empty())
            self.assertIn(b'RGB LGG', a.writes.get()[2])
            self.assertIn(b'Kb 2',b.writes.get()[2])
            for i,p in enumerate([a,b]):
                p.reads.put(report(buttons=2))
                p.reads.put(report(i,3+i,buttons=2))
            deadline(lambda: w.input.qsize()==other.input.qsize()==1)
            self.assertEqual(w.input.get()[2], report(0,3))
            self.assertEqual(other.input.get()[2],report(1,4))
        release.assert_called_once()
        self.assertTrue(a.closed.is_set() and b.closed.is_set())


class CompanionTests(unittest.TestCase):
    def setUp(self):
        self.host=Host()
        self.layout=ElementLayout(self.host,lambda *_:None)
        primary(self)
        full_primary(self)
        self.layout.extra_bank="rgb-lgg"
        self.worker=PanelWorkers(('kb',))
        self.worker.connected['kb']=ModuleSession(FakePanel('kb'),.5)
        self.peer=dual.Companion(self.worker,dual.DEFAULTS)
        self.layout.spare=self.peer
        self.screens=PanelScreens(lambda *_a,**_k:None,('kb','bt'),enabled=False)
        self.tick(.6)

    def tick(self,t,blocked=False):
        self.peer.tick(self.layout,self.screens,t,blocked)
        self.layout.advance(t)

    def send(self,t,index=0,delta=0,buttons=0,at=None):
        self.worker.input.put((t if at is None else at,'kb',report(index,delta,buttons)))
        self.tick(t)

    def test_native_y_and_reset_feedback_stays_on_second(self):
        self.send(1,1,-2)
        self.send(1.02,buttons=2)
        self.send(1.03,buttons=2)
        self.assertEqual(self.host.events,[('move','kb',1,-2),('button','kb',1,True),('button','kb',1,False)])
        self.assertEqual(self.peer.readouts.pending(1.1),['gamma_y'])
        self.peer.readouts.update({'gamma_y':Decimal('0.035')},1.15)
        self.tick(1.2)
        self.assertIn('0.035',plain(self.peer.last[1]))
        self.assertFalse(self.layout.readouts.entries)
        self.tick(6)
        self.assertIn('Gamma Y',plain(self.peer.last[1]))

    def test_rgb_and_temperature_interleave_and_restore(self):
        rgb=[]
        self.layout.set_rgb_channel=lambda *args:rgb.append(args)
        self.layout.input('kb', report(0,4),.9)
        self.send(1,3,2)
        self.assertEqual(self.host.events,[('button','bt',11,True),('button','bt',11,False)])
        primary_adj(self)
        self.tick(1.08)
        self.assertEqual(self.host.events[-1],('move','kb',2,2))
        self.assertTrue(rgb)
        self.tick(1.4)
        self.assertEqual(self.host.events[-1],('button','bt',8,False))
        full_primary(self)
        self.tick(1.5)
        self.assertIsNone(self.layout.offset_hop)
        self.assertEqual(self.layout.extra_bank,'rgb-lgg')
        self.assertIn('Temp',plain(self.peer.last[2]))

    def test_secondary_fine_and_bank_are_local(self):
        self.send(1,0,10,1<<KB_A)
        self.assertAlmostEqual(self.host.events[-1][-1],10*self.layout.preferences.resolve_fine)
        self.assertFalse(self.layout.fine)
        self.send(1.1,buttons=1<<KB_B)
        self.send(1.2,0,1)
        self.assertEqual(self.host.events[-1],('move','kb',3,1))
        self.assertEqual(self.layout.extra_bank,'rgb-lgg')
        self.assertIn('Contrast',plain(self.peer.last[1]))

    def test_drop_old_unconfirmed_and_paused_input(self):
        self.send(1.5,delta=5,at=.7)
        self.tick(1.7,True)
        self.send(1.8,delta=2,at=1.75)
        self.layout.set_active(False,2)
        self.send(2.1,delta=8)
        self.layout.set_page('edit',2.2)
        self.send(2.3,delta=4)
        self.assertEqual(self.host.events,[])

    def test_switching_tools_rejects_knobs(self):
        self.layout.on_display('kb',0,0,line('Curves'))
        self.send(1,delta=2)
        self.assertIn('Select Primary',plain(self.peer.last[0]))
        self.assertFalse(self.host.events)

    def test_each_control_adjusts_and_resets_the_expected_native_index(self):
        for bank, indices in [('A',[0,1,2,2,5,1,3,4,0,3,4,6]),('B',[3,4,6,7,5,8,0,1,2,9,10,11])]:
            for i,native in enumerate(indices):
                with self.subTest(bank=bank,index=i):
                    self.setUp()
                    self.peer.bank=bank
                    self.send(1,i,-3)
                    self.send(1.02,buttons=1<<i)
                    if bank=='A' and 3<=i<=8:
                        self.assertFalse(any(e[1]=='kb' for e in self.host.events))
                        primary_adj(self)
                        self.tick(1.1)
                    self.assertEqual([e for e in self.host.events if e[1]=='kb'],
                        [('move','kb',native,-3),('button','kb',native,True),('button','kb',native,False)])

    def test_focus_loss_cancels_pending_temperature_and_bank_change_clears_value(self):
        self.send(.9,0,1)
        self.peer.readouts.update({'lift_y':Decimal('0.009')},1.0)
        self.tick(1.01)
        self.assertIn('0.009',plain(self.peer.last[1]))
        self.send(1.1,buttons=1<<KB_B)
        self.assertFalse(self.peer.readouts.entries)
        self.send(1.2)
        self.send(1.21,buttons=1<<KB_B)
        self.send(1.3,3,2)
        self.layout.set_active(False,1.31)
        primary_adj(self)
        self.tick(1.4)
        self.assertEqual([e for e in self.host.events if e[1]=='kb'],[('move','kb',0,1)])

    def test_no_deferred_reset_after_disconnect(self):
        self.send(1,buttons=1<<3)
        self.worker.connected.clear()
        primary_adj(self)
        self.tick(1.15)
        self.assertFalse(any(e[1]=='kb' for e in self.host.events))

    def test_no_deferred_motion_after_delay(self):
        self.send(1,3,2)
        primary_adj(self)
        self.tick(1.5)
        self.assertFalse(any(e[1]=='kb' for e in self.host.events))

if __name__=='__main__':
    unittest.main()

