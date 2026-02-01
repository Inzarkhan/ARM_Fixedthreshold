from setuptools import setup
from Cython.Build import cythonize

setup(
    ext_modules = cythonize("/home/said/ARM/gem5/mul.py")
)
