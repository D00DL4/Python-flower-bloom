<h1>bloomsunflower</h1>

<p>Pure Python ASCII animation of a sunflower blooming petal by petal (with stem and leaves), paired with <strong>"Anna"</strong> spinning around it in 3D golden rings.</p>

<p>Rendered as ASCII art with a fisheye lens effect and shaded characters (<code> . : ; - = + * # % @</code>).</p>

<p><img src="preview.gif" alt="preview"></p>

<h2>Usage</h2>

<pre><code class="language-bash">pip install -r requirements.txt
python bloom_anna.py</code></pre>

<p>Higher resolution / finer detail:</p>

<pre><code class="language-bash">python bloom_anna.py --width 1920 --height 1080 --font-size 7</code></pre>

<h2>Controls</h2>

<p>While the animation is running, you can control playback and visuals in real time:</p>

<ul>
  <li><strong><code>Esc</code> / <code>Q</code></strong> — Closes the animation window.</li>
  <li><strong><code>R</code></strong> — Restarts the blooming animation from the beginning.</li>
  <li><strong><code>A</code></strong> — Toggles the orbiting <code>"Anna"</code> golden rings on or off.</li>
  <li><strong><code>W</code></strong> — Toggles the fisheye lens distortion effect on or off.</li>
  <li><strong><code>Space</code></strong> — Pauses or resumes the animation.</li>
</ul>

<h2>Files</h2>

<ul>
  <li><code>bloom_anna.py</code> — Main animation (sunflower + orbiting <code>"Anna"</code> rings)</li>
  <li><code>bloom3d.py</code> — Earlier version (flower only, no <code>"Anna"</code> or stem)</li>
  <li><code>preview.gif</code> — Sample output</li>
  <li><code>make_gif.py</code> — Generates <code>preview.gif</code> (requires <code>Pillow</code>)</li>
  <li><code>requirements.txt</code> — Dependencies (<code>pygame</code>, <code>numpy</code>)</li>
</ul>
