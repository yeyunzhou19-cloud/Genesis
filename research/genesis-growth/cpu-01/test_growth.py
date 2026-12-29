import unittest
import growth as g
from growth import np


class Growth(unittest.TestCase):
    def setUp(self):
        self.p = g.init(13,2)
        self.x = np.array([[1,2,3,4,8],[4,3,2,1,11]])
        self.y = np.array([1,1])

    def test_backward(self):
        p = self.p
        _,grad = g.run(p,self.x,self.y)
        rng = np.random.default_rng(91)
        for name,w in p.items():
            direction = rng.normal(size=w.shape)
            direction /= np.linalg.norm(direction)
            def loss(delta):
                return g.run({**p,name:w+delta*direction},self.x,self.y)[0]
            diff = (loss(1e-5)-loss(-1e-5))/2e-5
            self.assertAlmostEqual(diff,(direction*grad[name]).sum(),places=6,msg=name)

    def test_identity_and_learning(self):
        child = g.expand(self.p,True)
        before = g.run(self.p,self.x)
        np.testing.assert_array_equal(before,g.run(child,self.x))
        g.train(child,[(self.x,self.y)]*3)
        np.testing.assert_array_equal(before,g.run(self.p,self.x))
        for k in ['qkv','up','down','out']:
            self.assertFalse(np.array_equal(child['2'+k],g.expand(self.p,True)['2'+k]))

    def test_budget(self):
        n = g.STEPS*g.cost(3)//g.cost(2)
        self.assertLess(abs(n*g.cost(2)/(g.STEPS*g.cost(3))-1),.002)

    def test_no_leak(self):
        pool = np.indices((g.V,)*4).reshape(4,-1).T
        np.random.default_rng(123).shuffle(pool)
        reserved = set(map(tuple,pool[:512]))
        for x,y in g.batches(pool[512:],42,20,8):
            self.assertTrue(reserved.isdisjoint(map(tuple,x[:,:4])))
            np.testing.assert_array_equal(x[np.arange(g.B),x[:,4]-g.V],y)


if __name__ == '__main__':
    unittest.main()
